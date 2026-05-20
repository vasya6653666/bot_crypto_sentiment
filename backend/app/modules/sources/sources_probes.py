"""
Принудительные пробы источников.

Лёгкие HTTP/RPC-запросы, по результату которых пишем строку в
`sources_health_pings`. Используется как для ручной кнопки «Пробить»
на экране Sources, так и для фоновой задачи.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass

import httpx

from app.shared.shared_enums import SourceName


@dataclass(slots=True)
class ProbeResult:
    is_ok: bool
    latency_ms: int | None
    status_code: int | None
    error_message: str | None


_TIMEOUT = httpx.Timeout(connect=5.0, read=5.0, write=5.0, pool=5.0)


async def probe_source(name: str) -> ProbeResult:
    """Универсальная точка входа. Маппит имя на конкретного пробера."""
    handlers = {
        SourceName.DEXSCREENER.value: _probe_dexscreener,
        SourceName.PUMPFUN.value: _probe_pumpfun,
        SourceName.AI_PROXY.value: _probe_ai_proxy,
        SourceName.SOLANA_RPC.value: _probe_solana_rpc,
        SourceName.TELEGRAM_PARSER.value: _probe_telegram_parser,
        SourceName.REDDIT.value: _probe_reddit,
    }
    handler = handlers.get(name)
    if not handler:
        return ProbeResult(False, None, None, f"unknown source: {name}")
    try:
        return await handler()
    except Exception as exc:  # noqa: BLE001
        return ProbeResult(False, None, None, str(exc)[:240])


async def _measure(coro_factory) -> ProbeResult:
    """Помощник: измеряет latency, ловит исключения."""
    start = time.perf_counter()
    try:
        status_code, ok, msg = await coro_factory()
        latency_ms = int((time.perf_counter() - start) * 1000)
        return ProbeResult(is_ok=ok, latency_ms=latency_ms, status_code=status_code, error_message=msg)
    except (httpx.TimeoutException, asyncio.TimeoutError):
        return ProbeResult(False, None, None, "timeout")
    except httpx.RequestError as exc:
        return ProbeResult(False, None, None, f"request error: {exc}"[:240])


# ───────────── Конкретные пробы ─────────────

async def _probe_dexscreener() -> ProbeResult:
    async def factory():
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            # Лёгкий и стабильный endpoint — token-profiles.
            r = await client.get("https://api.dexscreener.com/token-profiles/latest/v1")
            ok = r.status_code == 200
            return r.status_code, ok, None if ok else f"http {r.status_code}"
    return await _measure(factory)


async def _probe_pumpfun() -> ProbeResult:
    """Pump.fun у нас отключён (Cloudflare 403/empty). Пингуем главную, чтобы знать состояние."""
    async def factory():
        async with httpx.AsyncClient(timeout=_TIMEOUT, follow_redirects=True) as client:
            r = await client.get("https://pump.fun/")
            ok = r.status_code in (200, 403)  # 403 ожидаем при Cloudflare
            return r.status_code, ok, None if ok else f"http {r.status_code}"
    return await _measure(factory)


async def _probe_ai_proxy() -> ProbeResult:
    """
    AI-прокси хранится в config.yaml бота. Берём base_url из YAML и пингуем
    `/health` или `/v1/models`. Если URL не задан — считаем источник «выключенным».
    """
    base_url = _read_ai_proxy_url()
    if not base_url:
        return ProbeResult(False, None, None, "не настроен base_url прокси")

    async def factory():
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            # сначала пробуем стандартный /health
            health_url = base_url.rstrip("/")
            for path in ("/health", "/v1/models", ""):
                try:
                    r = await client.get(health_url + path)
                    if r.status_code in (200, 401, 403):
                        return r.status_code, True, None
                except httpx.RequestError:
                    continue
            return None, False, "no usable endpoint"
    return await _measure(factory)


async def _probe_solana_rpc() -> ProbeResult:
    """Делаем JSON-RPC `getHealth` против Solana mainnet (или конфигурируемого RPC)."""
    rpc_url = _read_solana_rpc_url() or "https://api.mainnet-beta.solana.com"

    async def factory():
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            r = await client.post(rpc_url, json={"jsonrpc": "2.0", "id": 1, "method": "getHealth"})
            ok = r.status_code == 200 and "result" in r.text
            return r.status_code, ok, None if ok else r.text[:240]
    return await _measure(factory)


async def _probe_telegram_parser() -> ProbeResult:
    """
    У нас в боте Telegram-скрапер работает через Telethon (user-API).
    Серверной точки для проверки нет — отдаём «не реализовано».
    """
    return ProbeResult(False, None, None, "проба недоступна (требует сессии Telethon)")


async def _probe_reddit() -> ProbeResult:
    async def factory():
        async with httpx.AsyncClient(timeout=_TIMEOUT, headers={"User-Agent": "crypto-bot/1.0"}) as client:
            r = await client.get("https://www.reddit.com/r/CryptoMoonShots/.json?limit=1")
            ok = r.status_code == 200
            return r.status_code, ok, None if ok else f"http {r.status_code}"
    return await _measure(factory)


# ───────────── Чтение конфига бота ─────────────

def _read_ai_proxy_url() -> str | None:
    """Достаёт base_url прокси из config.yaml, если он есть."""
    try:
        import yaml
        from app.settings_app import get_settings
        path = get_settings().bot_config_yaml
        with open(path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
        return (cfg.get("analyzer") or {}).get("base_url")
    except Exception:
        return None


def _read_solana_rpc_url() -> str | None:
    try:
        import yaml
        from app.settings_app import get_settings
        path = get_settings().bot_config_yaml
        with open(path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
        return (cfg.get("solana") or {}).get("rpc_url")
    except Exception:
        return None
