"""
Слой доступа к БД и Redis для бота.

Заменяет JSON-Portfolio + subscribers.json. Использует те же модели,
что и backend (через `pip install -e backend`). Это исключает рассинхрон.

Главные особенности:
- Async-only: все методы — async, бот уже работает в asyncio-цикле.
- Декомпозиция: один класс отвечает только за свой кусок (положение,
  событие, сигнал, подписчик, health-пинг).
- Идемпотентные операции: повторный вызов не ломает состояние.
- Не закрывает engine: его жизненный цикл управляется приложением.
"""

from __future__ import annotations

import logging
import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import selectinload

# Регистрируем все ORM-модели
from app import all_models  # noqa: F401
from app.core.core_event_bus import CHANNELS, EventBus
from app.core.core_redis import get_redis
from app.modules.signals.signals_models import SignalDecision, SignalTokenSnapshot
from app.modules.sources.sources_models import SourceHealthPing
from app.modules.subscribers.subscribers_models import TelegramSubscriber
from app.modules.trades.trades_models import TradeEvent, TradePosition
from app.shared.shared_enums import (
    BotDecision,
    RiskLevel,
    SignalAction,
    SourceName,
    TradeEventType,
    TradeStatus,
)

logger = logging.getLogger("sentiment_bot.bot_data_access")


def _to_decimal(value: float | int | str | Decimal | None) -> Decimal:
    """Безопасное преобразование числа в Decimal через строку."""
    if value is None:
        return Decimal(0)
    return Decimal(str(value))


# ────────────────────────── Singleton: engine + session factory ──────────────────────────

_engine = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def _build_database_url() -> str:
    """
    Берём URL подключения к БД из переменной окружения или .env-файла backend'а.
    Бот использует ту же БД, что и API.
    """
    url = os.environ.get("BOT_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if url:
        return url
    # Резервный путь: подсасываем из backend/.env
    env_path = "/home/crypto_bot/backend/.env"
    try:
        with open(env_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("DATABASE_URL="):
                    return line.split("=", 1)[1]
    except OSError:
        pass
    raise RuntimeError(
        "Не задан DATABASE_URL для бота. Установите переменную окружения BOT_DATABASE_URL."
    )


def _get_session_factory() -> async_sessionmaker[AsyncSession]:
    global _engine, _session_factory
    if _session_factory is None:
        _engine = create_async_engine(
            _build_database_url(),
            pool_size=5,
            max_overflow=2,
            pool_recycle=1800,
            pool_pre_ping=True,
            future=True,
        )
        _session_factory = async_sessionmaker(
            bind=_engine,
            expire_on_commit=False,
            class_=AsyncSession,
            autoflush=False,
        )
    return _session_factory


# ────────────────────────── Внутренние утилиты ──────────────────────────


async def _publish_safe(channel: str, event_type: str, payload: dict) -> None:
    """Публикуем событие в Redis, гасим ошибки чтобы не валить торговлю."""
    try:
        await EventBus().publish(channel, event_type, payload)
    except Exception as exc:
        logger.debug("event publish failed: %s", exc)


# ────────────────────────── Работа со сделками ──────────────────────────


class BotTradesAccess:
    """Записи бота по позициям и событиям."""

    async def list_open(self) -> list[TradePosition]:
        async with _get_session_factory()() as session:
            stmt = select(TradePosition).where(TradePosition.status == TradeStatus.OPEN.value)
            return list(await session.scalars(stmt))

    async def open_positions_value_usd(self) -> float:
        positions = await self.list_open()
        return float(sum(p.entry_amount_usd for p in positions))

    async def total_pnl_usd(self) -> float:
        async with _get_session_factory()() as session:
            stmt = select(TradePosition).where(TradePosition.status != TradeStatus.OPEN.value)
            closed = list(await session.scalars(stmt))
        return float(sum(p.realized_pnl_usd for p in closed))

    async def find_open_by_address(self, token_address: str) -> TradePosition | None:
        async with _get_session_factory()() as session:
            stmt = select(TradePosition).where(
                TradePosition.token_address == token_address,
                TradePosition.status == TradeStatus.OPEN.value,
            )
            return await session.scalar(stmt)

    async def open_position(
        self,
        *,
        token_address: str,
        token_symbol: str,
        token_name: str | None,
        pair_address: str | None,
        entry_price_usd: float,
        amount_tokens: float,
        amount_usd: float,
        sentiment_score: float,
        analysis_summary: str,
        entry_tx_signature: str | None,
        is_dry_run: bool,
        signal_decision_id: uuid.UUID | None,
    ) -> TradePosition:
        """Создаёт позицию + entry-event + публикует событие."""
        now = datetime.now(tz=timezone.utc)
        async with _get_session_factory()() as session:
            position = TradePosition(
                token_address=token_address,
                token_symbol=token_symbol[:32],
                token_name=token_name,
                chain="solana",
                pair_address=pair_address,
                entry_price_usd=_to_decimal(entry_price_usd),
                entry_amount_usd=_to_decimal(amount_usd),
                entry_token_amount=_to_decimal(amount_tokens),
                current_price_usd=_to_decimal(entry_price_usd),
                highest_price_usd=_to_decimal(entry_price_usd),
                tokens_remaining=_to_decimal(amount_tokens),
                realized_pnl_usd=Decimal(0),
                unrealized_pnl_usd=Decimal(0),
                status=TradeStatus.OPEN.value,
                entry_signal_id=signal_decision_id,
                entry_tx_signature=entry_tx_signature,
                is_dry_run=is_dry_run,
                opened_at=now,
            )
            session.add(position)
            await session.flush()

            session.add(
                TradeEvent(
                    position_id=position.id,
                    type=TradeEventType.ENTRY.value,
                    price_usd=_to_decimal(entry_price_usd),
                    amount_token=_to_decimal(amount_tokens),
                    amount_usd=_to_decimal(amount_usd),
                    tx_signature=entry_tx_signature,
                    payload={
                        "summary": analysis_summary[:500],
                        "sentiment_score": sentiment_score,
                    },
                    created_at=now,
                )
            )

            # Привязываем сигнал к позиции, если был
            if signal_decision_id:
                await session.execute(
                    update(SignalDecision)
                    .where(SignalDecision.id == signal_decision_id)
                    .values(linked_position_id=position.id)
                )

            await session.commit()
            await session.refresh(position)

        await _publish_safe(
            CHANNELS.TRADES,
            "opened",
            {
                "id": str(position.id),
                "tokenSymbol": position.token_symbol,
                "tokenAddress": position.token_address,
                "entryPriceUsd": float(position.entry_price_usd),
                "entryAmountUsd": float(position.entry_amount_usd),
                "isDryRun": position.is_dry_run,
            },
        )
        return position

    async def update_price(
        self,
        position_id: uuid.UUID,
        *,
        current_price_usd: float,
        highest_price_usd: float,
        unrealized_pnl_usd: float,
    ) -> None:
        async with _get_session_factory()() as session:
            await session.execute(
                update(TradePosition)
                .where(TradePosition.id == position_id)
                .values(
                    current_price_usd=_to_decimal(current_price_usd),
                    highest_price_usd=_to_decimal(highest_price_usd),
                    unrealized_pnl_usd=_to_decimal(unrealized_pnl_usd),
                )
            )
            await session.commit()

        await _publish_safe(
            CHANNELS.TRADES,
            "updated",
            {
                "id": str(position_id),
                "currentPriceUsd": current_price_usd,
                "highestPriceUsd": highest_price_usd,
                "unrealizedPnlUsd": unrealized_pnl_usd,
            },
        )

    async def record_partial_tp(
        self,
        position_id: uuid.UUID,
        *,
        price_usd: float,
        amount_token: float,
        amount_usd: float,
        pnl_usd: float,
        tx_signature: str | None,
    ) -> None:
        async with _get_session_factory()() as session:
            position = await session.get(TradePosition, position_id)
            if not position:
                return
            new_remaining = position.tokens_remaining - _to_decimal(amount_token)
            if new_remaining < 0:
                new_remaining = Decimal(0)
            position.tokens_remaining = new_remaining
            position.realized_pnl_usd = position.realized_pnl_usd + _to_decimal(pnl_usd)
            position.partial_tp_taken = True

            session.add(
                TradeEvent(
                    position_id=position_id,
                    type=TradeEventType.PARTIAL_TP.value,
                    price_usd=_to_decimal(price_usd),
                    amount_token=_to_decimal(amount_token),
                    amount_usd=_to_decimal(amount_usd),
                    pnl_usd=_to_decimal(pnl_usd),
                    tx_signature=tx_signature,
                )
            )
            await session.commit()

    async def close_position(
        self,
        position_id: uuid.UUID,
        *,
        exit_price_usd: float,
        exit_amount_token: float,
        exit_amount_usd: float,
        pnl_usd: float,
        status: TradeStatus,
        exit_reason: str,
        exit_tx_signature: str | None,
    ) -> None:
        now = datetime.now(tz=timezone.utc)
        event_type_map = {
            TradeStatus.CLOSED_TP: TradeEventType.TAKE_PROFIT,
            TradeStatus.CLOSED_SL: TradeEventType.STOP_LOSS,
            TradeStatus.CLOSED_TRAILING: TradeEventType.TRAILING_STOP,
            TradeStatus.CLOSED_MANUAL: TradeEventType.MANUAL_CLOSE,
        }
        event_type = event_type_map.get(status, TradeEventType.MANUAL_CLOSE)

        async with _get_session_factory()() as session:
            position = await session.get(TradePosition, position_id)
            if not position:
                return
            position.status = status.value
            position.exit_reason = exit_reason
            position.exit_tx_signature = exit_tx_signature
            position.closed_at = now
            position.exit_price_usd = _to_decimal(exit_price_usd)
            position.realized_pnl_usd = position.realized_pnl_usd + _to_decimal(pnl_usd)
            position.tokens_remaining = Decimal(0)
            position.unrealized_pnl_usd = Decimal(0)

            session.add(
                TradeEvent(
                    position_id=position_id,
                    type=event_type.value,
                    price_usd=_to_decimal(exit_price_usd),
                    amount_token=_to_decimal(exit_amount_token),
                    amount_usd=_to_decimal(exit_amount_usd),
                    pnl_usd=_to_decimal(pnl_usd),
                    tx_signature=exit_tx_signature,
                    created_at=now,
                )
            )
            await session.commit()

        await _publish_safe(
            CHANNELS.TRADES,
            "closed",
            {
                "id": str(position_id),
                "status": status.value,
                "exitPriceUsd": exit_price_usd,
                "pnlUsd": pnl_usd,
                "reason": exit_reason,
            },
        )


# ────────────────────────── Работа с AI-сигналами ──────────────────────────


class BotSignalsAccess:
    """Запись AI-решений (decision + snapshot)."""

    async def record_decision(
        self,
        *,
        token_address: str,
        token_symbol: str,
        token_age_minutes: float,
        ai_action: str,
        ai_score: float,
        ai_confidence: float,
        ai_risk_level: str,
        ai_scam_probability: float,
        ai_reasoning: str,
        ai_red_flags: list[str],
        ai_green_flags: list[str],
        ai_raw_response: dict,
        bot_decision: BotDecision,
        bot_decision_reason: str | None,
        snapshot: dict,
    ) -> uuid.UUID:
        """Создаёт запись о решении + snapshot. Возвращает UUID решения."""
        async with _get_session_factory()() as session:
            decision = SignalDecision(
                token_address=token_address,
                token_symbol=token_symbol[:32],
                token_age_minutes=_to_decimal(token_age_minutes),
                ai_action=self._to_action(ai_action),
                ai_score=_to_decimal(ai_score),
                ai_confidence=_to_decimal(ai_confidence),
                ai_risk_level=self._to_risk(ai_risk_level),
                ai_scam_probability=_to_decimal(ai_scam_probability),
                ai_reasoning=ai_reasoning[:4000],
                ai_red_flags=list(ai_red_flags or []),
                ai_green_flags=list(ai_green_flags or []),
                ai_raw_response=ai_raw_response,
                bot_decision=bot_decision.value,
                bot_decision_reason=(bot_decision_reason or "")[:255] or None,
            )
            session.add(decision)
            await session.flush()

            session.add(
                SignalTokenSnapshot(
                    decision_id=decision.id,
                    liquidity_usd=_to_decimal(snapshot.get("liquidity_usd")),
                    volume_5m_usd=_to_decimal(snapshot.get("volume_5m_usd")),
                    volume_1h_usd=_to_decimal(snapshot.get("volume_1h_usd")),
                    volume_24h_usd=_to_decimal(snapshot.get("volume_24h_usd")),
                    txns_5m_buys=int(snapshot.get("txns_5m_buys") or 0),
                    txns_5m_sells=int(snapshot.get("txns_5m_sells") or 0),
                    txns_24h_buys=int(snapshot.get("txns_24h_buys") or 0),
                    txns_24h_sells=int(snapshot.get("txns_24h_sells") or 0),
                    buy_sell_ratio_24h=_to_decimal(snapshot.get("buy_sell_ratio_24h")),
                    holders_count=snapshot.get("holders_count"),
                    price_change_5m=_to_decimal(snapshot.get("price_change_5m")),
                    price_change_1h=_to_decimal(snapshot.get("price_change_1h")),
                    price_change_24h=_to_decimal(snapshot.get("price_change_24h")),
                    pair_created_at=snapshot.get("pair_created_at") or datetime.now(tz=timezone.utc),
                    mentions_telegram=int(snapshot.get("mentions_telegram") or 0),
                    mentions_reddit=int(snapshot.get("mentions_reddit") or 0),
                    raw_metrics=snapshot.get("raw_metrics") or {},
                )
            )
            await session.commit()
            decision_id = decision.id

        await _publish_safe(
            CHANNELS.SIGNALS,
            "created",
            {
                "id": str(decision_id),
                "tokenSymbol": token_symbol,
                "tokenAddress": token_address,
                "action": ai_action,
                "score": ai_score,
                "botDecision": bot_decision.value,
            },
        )
        return decision_id

    @staticmethod
    def _to_action(value: str) -> str:
        try:
            return SignalAction(value).value
        except ValueError:
            return SignalAction.SKIP.value

    @staticmethod
    def _to_risk(value: str) -> str:
        try:
            return RiskLevel(value).value
        except ValueError:
            return RiskLevel.HIGH.value


# ────────────────────────── Работа с подписчиками ──────────────────────────


class BotSubscribersAccess:
    """Управление подписчиками Telegram-нотификатора."""

    async def list_chat_ids(self, *, only_enabled: bool = True) -> list[int]:
        async with _get_session_factory()() as session:
            stmt = select(TelegramSubscriber.chat_id, TelegramSubscriber.notifications_enabled,
                           TelegramSubscriber.is_blocked_by_user)
            rows = (await session.execute(stmt)).all()
        if only_enabled:
            return [
                int(chat_id)
                for chat_id, enabled, blocked in rows
                if enabled and not blocked
            ]
        return [int(chat_id) for chat_id, _, _ in rows]

    async def admin_chat_ids(self) -> list[int]:
        async with _get_session_factory()() as session:
            stmt = select(TelegramSubscriber.chat_id).where(
                TelegramSubscriber.is_admin.is_(True),
                TelegramSubscriber.notifications_enabled.is_(True),
                TelegramSubscriber.is_blocked_by_user.is_(False),
            )
            rows = (await session.scalars(stmt)).all()
        return [int(c) for c in rows]

    async def add(self, chat_id: int, *, username: str | None = None,
                  first_name: str | None = None) -> bool:
        """Добавляет нового подписчика. Возвращает True, если был создан."""
        async with _get_session_factory()() as session:
            existing = await session.scalar(
                select(TelegramSubscriber).where(TelegramSubscriber.chat_id == chat_id)
            )
            if existing:
                # сбрасываем блок и обновляем имена
                if existing.is_blocked_by_user:
                    existing.is_blocked_by_user = False
                if username and existing.username != username:
                    existing.username = username
                if first_name and existing.first_name != first_name:
                    existing.first_name = first_name
                await session.commit()
                return False
            session.add(
                TelegramSubscriber(
                    chat_id=chat_id,
                    username=username,
                    first_name=first_name,
                )
            )
            await session.commit()
            return True

    async def disable(self, chat_id: int) -> None:
        async with _get_session_factory()() as session:
            await session.execute(
                update(TelegramSubscriber)
                .where(TelegramSubscriber.chat_id == chat_id)
                .values(notifications_enabled=False)
            )
            await session.commit()

    async def mark_blocked(self, chat_id: int) -> None:
        async with _get_session_factory()() as session:
            await session.execute(
                update(TelegramSubscriber)
                .where(TelegramSubscriber.chat_id == chat_id)
                .values(is_blocked_by_user=True)
            )
            await session.commit()

    async def get_last_update_id(self) -> int:
        """Хранится в Redis (не в БД), чтобы не плодить таблицы."""
        try:
            value = await get_redis().get("bot:tg_notifier:last_update_id")
            return int(value) if value else 0
        except Exception:
            return 0

    async def set_last_update_id(self, value: int) -> None:
        try:
            await get_redis().set("bot:tg_notifier:last_update_id", value)
        except Exception:
            pass


# ────────────────────────── Health-пинги источников ──────────────────────────


class BotSourcesAccess:
    """Сохранение пингов источников для дашборда."""

    async def record_ping(
        self,
        *,
        source: SourceName,
        is_ok: bool,
        latency_ms: int | None = None,
        status_code: int | None = None,
        error_message: str | None = None,
    ) -> None:
        try:
            async with _get_session_factory()() as session:
                session.add(
                    SourceHealthPing(
                        source_name=source.value,
                        is_ok=is_ok,
                        latency_ms=latency_ms,
                        status_code=status_code,
                        error_message=(error_message or "")[:1000] or None,
                    )
                )
                await session.commit()
        except Exception as exc:
            logger.debug("health ping save failed: %s", exc)


# ────────────────────────── Singleton доступа ──────────────────────────


class BotDataAccess:
    """Точка входа: один экземпляр на бот."""

    def __init__(self) -> None:
        self.trades = BotTradesAccess()
        self.signals = BotSignalsAccess()
        self.subscribers = BotSubscribersAccess()
        self.sources = BotSourcesAccess()

    async def open_positions_count(self) -> int:
        return len(await self.trades.list_open())


_data_access: BotDataAccess | None = None


def get_bot_data_access() -> BotDataAccess:
    global _data_access
    if _data_access is None:
        _data_access = BotDataAccess()
    return _data_access
