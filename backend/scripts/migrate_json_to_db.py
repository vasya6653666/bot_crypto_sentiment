"""
Идемпотентная миграция данных бота из JSON в Postgres.

Использование:
    /home/crypto_bot/backend/venv/bin/python -m scripts.migrate_json_to_db

Что делает:
    - data/trades.json     -> trades_positions + trades_events (синтетический entry-event)
    - data/subscribers.json -> subscribers_telegram

Запуск можно повторять — дублей не будет.
"""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select

from app import all_models  # noqa: F401  — регистрирует все модели в metadata
from app.core.core_database import get_session_factory
from app.core.core_logging import configure_logging, get_logger
from app.modules.subscribers.subscribers_models import TelegramSubscriber
from app.modules.trades.trades_models import TradeEvent, TradePosition
from app.settings_app import get_settings
from app.shared.shared_enums import TradeEventType, TradeStatus


def _to_decimal(value) -> Decimal:
    """Безопасное преобразование числа в Decimal через строку (no float-noise)."""
    return Decimal(str(value or 0))


def _parse_dt(s: str | None) -> datetime:
    if not s:
        return datetime.now(tz=timezone.utc)
    return datetime.fromisoformat(s)


async def _migrate_trades(session, log) -> tuple[int, int]:
    """
    Импортирует data/trades.json. Возвращает (created, skipped).
    Идемпотентность — по (token_address, opened_at).
    """
    trades_path = Path(get_settings().bot_project_root) / "data" / "trades.json"
    if not trades_path.exists():
        log.info("trades_json_missing", path=str(trades_path))
        return (0, 0)

    payload = json.loads(trades_path.read_text(encoding="utf-8"))
    items = payload.get("trades", [])
    created = skipped = 0

    for raw in items:
        opened_at = _parse_dt(raw.get("timestamp"))
        token_address = raw["token_address"]

        # дедуп: ищем по (адрес + время входа)
        exists = await session.scalar(
            select(TradePosition).where(
                TradePosition.token_address == token_address,
                TradePosition.opened_at == opened_at,
            )
        )
        if exists:
            skipped += 1
            continue

        entry_price = _to_decimal(raw.get("entry_price_usd"))
        amount_tokens = _to_decimal(raw.get("amount_tokens"))
        amount_remaining = _to_decimal(raw.get("amount_remaining"))
        # если бот ещё не реализовал «остаток», подставим amount_tokens
        tokens_remaining = amount_remaining if amount_remaining > 0 else amount_tokens
        highest_price = _to_decimal(raw.get("highest_price_usd")) or entry_price

        status_raw = raw.get("status", "open")
        status = (
            TradeStatus.OPEN
            if status_raw == "open"
            else TradeStatus.CLOSED_TP
            if "tp" in status_raw
            else TradeStatus.CLOSED_SL
        )

        position = TradePosition(
            token_address=token_address,
            token_symbol=raw.get("token_symbol", "UNKNOWN")[:32],
            chain="solana",
            entry_price_usd=entry_price,
            entry_amount_usd=_to_decimal(raw.get("position_usd")),
            entry_token_amount=amount_tokens,
            current_price_usd=highest_price,
            highest_price_usd=highest_price,
            partial_tp_taken=bool(raw.get("partial_taken", False)),
            tokens_remaining=tokens_remaining,
            realized_pnl_usd=_to_decimal(raw.get("pnl_usd")),
            unrealized_pnl_usd=Decimal(0),
            status=status.value,
            entry_tx_signature=raw.get("entry_tx") or None,
            exit_tx_signature=raw.get("exit_tx") or None,
            is_dry_run=raw.get("entry_tx") in (None, "", "DRY_RUN"),
            opened_at=opened_at,
            closed_at=None if status == TradeStatus.OPEN else _parse_dt(raw.get("timestamp")),
            exit_price_usd=(
                _to_decimal(raw.get("exit_price_usd"))
                if raw.get("exit_price_usd") and Decimal(str(raw["exit_price_usd"])) > 0
                else None
            ),
        )
        session.add(position)
        await session.flush()  # получаем position.id

        # Один синтетический entry-event
        session.add(
            TradeEvent(
                position_id=position.id,
                type=TradeEventType.ENTRY.value,
                price_usd=entry_price,
                amount_token=amount_tokens,
                amount_usd=position.entry_amount_usd,
                tx_signature=position.entry_tx_signature,
                payload={"source": "json_migration", "summary": raw.get("analysis_summary", "")},
                created_at=opened_at,
            )
        )
        created += 1

    return (created, skipped)


async def _migrate_subscribers(session, log) -> tuple[int, int]:
    subs_path = Path(get_settings().bot_project_root) / "data" / "subscribers.json"
    if not subs_path.exists():
        log.info("subscribers_json_missing", path=str(subs_path))
        return (0, 0)

    payload = json.loads(subs_path.read_text(encoding="utf-8"))
    raw_chat_ids = payload.get("subscribers", [])
    created = skipped = 0

    for raw_id in raw_chat_ids:
        try:
            chat_id = int(raw_id)
        except (TypeError, ValueError):
            continue

        exists = await session.scalar(
            select(TelegramSubscriber).where(TelegramSubscriber.chat_id == chat_id)
        )
        if exists:
            skipped += 1
            continue

        # ADMIN_CHAT_ID = 1717795781 — помечаем админом
        is_admin = chat_id == 1717795781
        session.add(TelegramSubscriber(chat_id=chat_id, is_admin=is_admin))
        created += 1

    return (created, skipped)


async def main() -> int:
    configure_logging()
    log = get_logger("migrate_json")

    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            tr_created, tr_skipped = await _migrate_trades(session, log)
            sub_created, sub_skipped = await _migrate_subscribers(session, log)
            await session.commit()
        except Exception as e:
            await session.rollback()
            log.exception("migration_failed", error=str(e))
            return 1

    log.info(
        "migration_done",
        trades_created=tr_created,
        trades_skipped=tr_skipped,
        subscribers_created=sub_created,
        subscribers_skipped=sub_skipped,
    )
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
