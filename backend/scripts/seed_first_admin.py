"""
Сидинг первого администратора.

Идемпотентен:
- если админ существует — ничего не делает.
- если нет — создаёт `admin` со случайным паролем и печатает его в stdout.

Использование:
    /home/crypto_bot/backend/venv/bin/python -m scripts.seed_first_admin
    /home/crypto_bot/backend/venv/bin/python -m scripts.seed_first_admin --password 'MyPassword123'
"""

from __future__ import annotations

import argparse
import asyncio
import secrets
import sys

from sqlalchemy import select

from app import all_models  # noqa: F401  — регистрируем все модели
from app.core.core_database import get_session_factory
from app.core.core_logging import configure_logging, get_logger
from app.core.core_security import hash_password
from app.modules.auth.auth_models import User
from app.shared.shared_enums import UserRole


async def main(username: str, password: str | None) -> int:
    configure_logging()
    log = get_logger("seed_admin")

    factory = get_session_factory()
    async with factory() as session:
        existing = await session.scalar(select(User).where(User.username == username))
        if existing:
            log.info("admin_exists", username=username, id=str(existing.id))
            print(f"Пользователь '{username}' уже существует — пропуск.", file=sys.stderr)
            return 0

        if not password:
            password = secrets.token_urlsafe(16)

        user = User(
            username=username,
            password_hash=hash_password(password),
            role=UserRole.ADMIN.value,
            is_active=True,
        )
        session.add(user)
        await session.commit()

        log.info("admin_created", username=username, id=str(user.id))
        # Пароль печатаем в stdout, чтобы оператор сразу его сохранил
        print("=" * 60)
        print("Создан администратор:")
        print(f"  Логин:   {username}")
        print(f"  Пароль:  {password}")
        print("СОХРАНИТЕ ПАРОЛЬ — он не будет показан повторно.")
        print("=" * 60)
        return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Сидинг первого администратора")
    parser.add_argument("--username", default="admin")
    parser.add_argument("--password", default=None)
    args = parser.parse_args()
    sys.exit(asyncio.run(main(args.username, args.password)))
