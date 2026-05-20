"""
Доступ к БД для домена auth. Только запросы — никакой бизнес-логики.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.auth_models import LoginAttempt, RefreshToken, User
from app.shared.shared_base_repository import SharedBaseRepository


class AuthRepository(SharedBaseRepository[User]):
    model = User

    # ── users ──
    async def get_by_username(self, username: str) -> User | None:
        stmt = select(User).where(User.username == username)
        return await self.session.scalar(stmt)

    async def get_by_telegram_id(self, telegram_id: int) -> User | None:
        stmt = select(User).where(User.telegram_id == telegram_id)
        return await self.session.scalar(stmt)

    async def update_last_login(self, user_id: uuid.UUID, now: datetime) -> None:
        stmt = update(User).where(User.id == user_id).values(last_login_at=now)
        await self.session.execute(stmt)

    async def create_user(self, user: User) -> User:
        self.session.add(user)
        await self.session.flush()
        return user

    # ── refresh tokens ──
    async def get_refresh_by_jti(self, jti: str) -> RefreshToken | None:
        stmt = select(RefreshToken).where(RefreshToken.jti == jti)
        return await self.session.scalar(stmt)

    async def save_refresh(self, token: RefreshToken) -> RefreshToken:
        self.session.add(token)
        await self.session.flush()
        return token

    async def revoke_refresh(self, jti: str, replaced_by: str | None, now: datetime) -> None:
        stmt = (
            update(RefreshToken)
            .where(RefreshToken.jti == jti, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now, replaced_by_jti=replaced_by)
        )
        await self.session.execute(stmt)

    # ── login attempts ──
    async def log_login_attempt(self, attempt: LoginAttempt) -> None:
        self.session.add(attempt)
        await self.session.flush()

    async def count_recent_failures(
        self, ip_address: str | None, since: datetime
    ) -> int:
        if not ip_address:
            return 0
        stmt = (
            select(LoginAttempt)
            .where(
                LoginAttempt.ip_address == ip_address,
                LoginAttempt.success.is_(False),
                LoginAttempt.created_at >= since,
            )
        )
        result = await self.session.scalars(stmt)
        return len(result.all())
