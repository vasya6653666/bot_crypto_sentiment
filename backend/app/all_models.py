"""
Один import-узел, который тянет ВСЕ ORM-модели проекта.

Используется:
    - alembic/env.py для autogenerate
    - скриптами/CLI чтобы все таблицы были видны mapper'у SQLAlchemy

Без него FK на «соседние» домены ломаются с NoReferencedTableError,
если в текущем коде импортирован только один из доменов.
"""

from app.modules.audit import audit_models  # noqa: F401
from app.modules.auth import auth_models  # noqa: F401
from app.modules.control import control_models  # noqa: F401
from app.modules.settings import settings_models  # noqa: F401
from app.modules.signals import signals_models  # noqa: F401
from app.modules.sources import sources_models  # noqa: F401
from app.modules.subscribers import subscribers_models  # noqa: F401
from app.modules.trades import trades_models  # noqa: F401
