"""
Бизнес-логика домена signals.

Список / детали / тестовый прогон через Claude. Тест не пишет сделки —
вызывает анализатор бота с текущим промптом и возвращает JSON-результат.
"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.signals.signals_exceptions import (
    SignalNotFoundError,
    SnapshotMissingError,
)
from app.modules.signals.signals_repository import SignalsRepository
from app.modules.signals.signals_schemas import (
    SignalDetailDto,
    SignalSummaryDto,
    SignalTokenSnapshotDto,
)


class SignalsService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = SignalsRepository(session)

    async def list_paginated(
        self,
        *,
        actions: list[str] | None,
        risks: list[str] | None,
        score_min: float | None,
        score_max: float | None,
        q: str | None,
        from_iso: str | None,
        to_iso: str | None,
        offset: int,
        limit: int,
    ) -> tuple[list[SignalSummaryDto], int]:
        items, total = await self.repo.list_paginated(
            actions=actions, risks=risks,
            score_min=score_min, score_max=score_max,
            q=q, from_iso=from_iso, to_iso=to_iso,
            offset=offset, limit=limit,
        )

        # P&L для тех сигналов, по которым были сделки и они закрылись
        result: list[SignalSummaryDto] = []
        for d in items:
            final_pnl = await self.repo.get_final_pnl(d.id)
            result.append(self._to_summary(d, final_pnl))
        return result, total

    async def get_detail(self, decision_id: uuid.UUID) -> SignalDetailDto:
        decision = await self.repo.get_by_id(decision_id)
        if not decision:
            raise SignalNotFoundError()

        snapshot = await self.repo.get_snapshot(decision_id)
        if not snapshot:
            raise SnapshotMissingError()

        final_pnl = await self.repo.get_final_pnl(decision_id)
        summary = self._to_summary(decision, final_pnl)

        return SignalDetailDto(
            **summary.model_dump(by_alias=False),
            red_flags=list(decision.ai_red_flags or []),
            green_flags=list(decision.ai_green_flags or []),
            raw_response=decision.ai_raw_response,
            prompt_version_id=decision.ai_prompt_version_id,
            snapshot=SignalTokenSnapshotDto(
                liquidity_usd=float(snapshot.liquidity_usd),
                volume_5m_usd=float(snapshot.volume_5m_usd),
                volume_1h_usd=float(snapshot.volume_1h_usd),
                volume_24h_usd=float(snapshot.volume_24h_usd),
                txns_5m_buys=snapshot.txns_5m_buys,
                txns_5m_sells=snapshot.txns_5m_sells,
                txns_24h_buys=snapshot.txns_24h_buys,
                txns_24h_sells=snapshot.txns_24h_sells,
                buy_sell_ratio_24h=float(snapshot.buy_sell_ratio_24h),
                holders_count=snapshot.holders_count,
                price_change_5m=float(snapshot.price_change_5m),
                price_change_1h=float(snapshot.price_change_1h),
                price_change_24h=float(snapshot.price_change_24h),
                pair_created_at=snapshot.pair_created_at,
                mentions_telegram=snapshot.mentions_telegram,
                mentions_reddit=snapshot.mentions_reddit,
            ),
        )

    @staticmethod
    def _to_summary(decision, final_pnl: float | None) -> SignalSummaryDto:
        return SignalSummaryDto(
            id=decision.id,
            analyzed_at=decision.analyzed_at,
            token_address=decision.token_address,
            token_symbol=decision.token_symbol,
            token_age_minutes=float(decision.token_age_minutes),
            action=decision.ai_action,
            score=float(decision.ai_score),
            confidence=float(decision.ai_confidence),
            risk_level=decision.ai_risk_level,
            scam_probability=float(decision.ai_scam_probability),
            reasoning=decision.ai_reasoning,
            bot_decision=decision.bot_decision,
            bot_decision_reason=decision.bot_decision_reason,
            final_pnl_usd=final_pnl,
        )
