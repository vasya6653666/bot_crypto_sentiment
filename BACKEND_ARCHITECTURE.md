# Архитектура бэкенда — Crypto Sentiment Bot

> Проектная документация серверной части веб-панели управления ботом.
> Стек: **FastAPI + PostgreSQL + Redis + SQLAlchemy 2 + Alembic + JWT**.
> Бот (`/home/crypto_bot/src/`) остаётся отдельным процессом под `systemd`. Бэкенд — это второй процесс (`crypto-api.service`), который читает БД, конфиг, управляет сервисом бота и отдаёт данные фронту.

**Версия**: 1.0
**Дата**: 19.05.2026

---

## 1. Цели и ограничения

### 1.1 Что должна решать архитектура

1. **Модульность**: каждый раздел сайта (Дашборд / Сделки / Сигналы / Источники / Настройки / Подписчики / Логи / Управление сервисом / Авторизация) — самостоятельный домен с собственным набором эндпоинтов, схем, сервисов и моделей.
2. **Масштабируемость**: добавление нового раздела не требует трогать другие. Глобальная конфигурация — через `core/`.
3. **Уникальные имена файлов**: внутри домена все файлы имеют префикс домена (`trades_router.py`, `trades_service.py`, `trades_models.py`). Никаких безликих `models.py` в десяти папках.
4. **Никакого «общего хранилища»**: каждый домен владеет своими таблицами и сервисами; межмодульное взаимодействие только через явные интерфейсы (события / Public API сервиса).
5. **Безопасность по умолчанию**: JWT-аутентификация на каждом приватном эндпоинте, шифрование секретов в БД, audit-log на каждое действие.
6. **Разделение бота и API**: бот по-прежнему пишет в БД (вместо JSON), API только читает / правит конфиг / управляет сервисом. Никаких внутрипроцессных вызовов.

### 1.2 Out of scope

- Multi-tenant / SaaS-биллинг.
- GraphQL (только REST + WebSocket).
- Микросервисы — это монолит с чёткими модулями (modular monolith).

---

## 2. Высокоуровневая схема

```
┌─────────────┐         ┌─────────────────────────────────────────┐
│   Браузер   │ ◀─HTTPS▶│         crypto-api (FastAPI)            │
│ (фронтенд)  │ ◀─WSS──▶│  ┌───────────────────────────────────┐  │
└─────────────┘         │  │  app/api  → Routers (по доменам) │  │
                        │  │  app/modules/* → Сервисы и модели │  │
                        │  │  app/core/*   → Инфраструктура    │  │
                        │  └───────────┬───────────────────────┘  │
                        └──────────────┼──────────────────────────┘
                                       │
                  ┌────────────────────┼────────────────────┐
                  │                    │                    │
              ┌───▼────┐         ┌─────▼─────┐         ┌────▼────┐
              │Postgres│         │   Redis   │         │ systemd │
              │ (state)│         │(pubsub,   │         │ (bot    │
              │        │         │ cache,    │         │ control)│
              └────▲───┘         │ rate-limit)│        └─────────┘
                   │             └─────▲─────┘
                   │                   │
            ┌──────┴───────────────────┴──────┐
            │   crypto-bot (тот же Python)    │
            │   src/main.py — пишет сделки,   │
            │   сигналы, метрики прямо в БД   │
            │   и шлёт события в Redis pubsub │
            └─────────────────────────────────┘
```

**Ключевая идея**: бот и API общаются через **PostgreSQL** (источник правды) и **Redis pub/sub** (realtime-события). Прямого RPC между ними нет — это даёт устойчивость: если API упал, бот продолжает торговать.

---

## 3. Каталог проекта

Размещение: `/home/crypto_bot/backend/` (рядом с уже существующим ботом). Это отдельный Python-пакет с собственным `pyproject.toml`, но тот же `venv` или новый — на выбор.

```
/home/crypto_bot/backend/
├── pyproject.toml                   # Зависимости API (FastAPI, SQLAlchemy, Alembic, Redis…)
├── README.md
├── crypto-api.service               # systemd unit (uvicorn)
├── alembic.ini
├── alembic/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/                    # Миграции БД
│
└── app/
    ├── __init__.py
    ├── main_asgi.py                 # Точка входа: FastAPI() + lifespan + middlewares
    ├── settings_app.py              # Pydantic Settings (env vars)
    │
    ├── api/                         # Сборка всех роутеров в один APIRouter
    │   ├── __init__.py
    │   ├── api_v1_router.py         # /api/v1 + include_router из всех доменов
    │   └── api_dependencies.py      # Общие FastAPI Depends (current_user, db_session, …)
    │
    ├── core/                        # Инфраструктура. Не зависит от доменов.
    │   ├── __init__.py
    │   ├── core_database.py         # Engine, AsyncSessionLocal, Base
    │   ├── core_redis.py            # Async Redis client (cache + pubsub)
    │   ├── core_security.py         # Хэширование паролей, JWT encode/decode, шифрование секретов
    │   ├── core_logging.py          # structlog/logging setup
    │   ├── core_event_bus.py        # Pub/sub-обёртка над Redis (для realtime-событий)
    │   ├── core_pagination.py       # PageParams, Page[T] generic
    │   ├── core_exceptions.py       # AppException иерархия + handlers
    │   ├── core_middlewares.py      # Request-id, audit, CORS, rate-limit
    │   └── core_types.py            # NewType, Enum'ы общего пользования
    │
    ├── shared/                      # Кросс-доменные DTO и базовые классы
    │   ├── __init__.py
    │   ├── shared_base_model.py     # Базовый ORM-класс с id/created_at/updated_at
    │   ├── shared_base_schema.py    # Базовый pydantic BaseModel (camelCase)
    │   ├── shared_base_repository.py# CRUD-генерик
    │   └── shared_enums.py          # TradeStatus, SignalAction, RiskLevel, ServiceMode…
    │
    ├── modules/                     # ★ ДОМЕНЫ ★ Каждый — отдельный раздел сайта.
    │   ├── __init__.py
    │   │
    │   ├── auth/                    # 1. Авторизация
    │   │   ├── auth_router.py
    │   │   ├── auth_service.py
    │   │   ├── auth_repository.py
    │   │   ├── auth_models.py       # User, RefreshToken, LoginAttempt
    │   │   ├── auth_schemas.py
    │   │   ├── auth_dependencies.py # require_user, require_admin
    │   │   └── auth_exceptions.py
    │   │
    │   ├── dashboard/               # 2. Дашборд (агрегаты для главной)
    │   │   ├── dashboard_router.py
    │   │   ├── dashboard_service.py
    │   │   └── dashboard_schemas.py # DashboardKpiResponse, ActiveTradesSnapshot…
    │   │   # своих таблиц нет — только агрегации поверх trades/signals
    │   │
    │   ├── trades/                  # 3. Сделки (открытые + история)
    │   │   ├── trades_router.py
    │   │   ├── trades_service.py
    │   │   ├── trades_repository.py
    │   │   ├── trades_models.py     # TradePosition, TradeEvent
    │   │   ├── trades_schemas.py
    │   │   └── trades_calculator.py # Расчёт P&L, win-rate, drawdown
    │   │
    │   ├── signals/                 # 4. AI-сигналы
    │   │   ├── signals_router.py
    │   │   ├── signals_service.py
    │   │   ├── signals_repository.py
    │   │   ├── signals_models.py    # SignalDecision, TokenSnapshot
    │   │   └── signals_schemas.py
    │   │
    │   ├── sources/                 # 5. Источники данных (DexScreener, Telegram, AI proxy…)
    │   │   ├── sources_router.py
    │   │   ├── sources_service.py
    │   │   ├── sources_repository.py
    │   │   ├── sources_models.py    # SourceHealthPing, SourceUsageStat
    │   │   ├── sources_schemas.py
    │   │   └── sources_probes.py    # Активные пинги внешних API
    │   │
    │   ├── settings/                # 6. Настройки бота (вся конфигурация)
    │   │   ├── settings_router.py
    │   │   ├── settings_service.py  # Чтение/запись в БД + reload бота через signal
    │   │   ├── settings_repository.py
    │   │   ├── settings_models.py   # ConfigEntry, ConfigVersion, AiPromptVersion
    │   │   ├── settings_schemas.py  # Sub-schemas: StrategySettings, AiSettings, …
    │   │   ├── settings_validators.py
    │   │   └── settings_yaml_sync.py# Синхронизация БД ↔ config.yaml
    │   │
    │   ├── subscribers/             # 7. Подписчики Telegram
    │   │   ├── subscribers_router.py
    │   │   ├── subscribers_service.py
    │   │   ├── subscribers_repository.py
    │   │   ├── subscribers_models.py# TelegramSubscriber, BroadcastMessage
    │   │   └── subscribers_schemas.py
    │   │
    │   ├── logs/                    # 8. Просмотр логов journalctl
    │   │   ├── logs_router.py
    │   │   ├── logs_service.py      # Чтение journalctl + tail через WS
    │   │   ├── logs_streamer.py     # Реалтайм-стрим
    │   │   └── logs_schemas.py
    │   │
    │   ├── control/                 # 9. Управление сервисом
    │   │   ├── control_router.py
    │   │   ├── control_service.py   # systemctl wrapper, git pull
    │   │   ├── control_models.py    # ServiceActionLog
    │   │   ├── control_schemas.py
    │   │   └── control_systemd.py   # Низкоуровневая обёртка над systemctl
    │   │
    │   ├── health/                  # Health-checks (liveness/readiness)
    │   │   ├── health_router.py
    │   │   ├── health_service.py
    │   │   └── health_schemas.py
    │   │
    │   ├── audit/                   # Аудит действий пользователей (cross-cutting log)
    │   │   ├── audit_router.py
    │   │   ├── audit_service.py
    │   │   ├── audit_models.py      # AuditLogEntry
    │   │   └── audit_schemas.py
    │   │
    │   └── realtime/                # 10. WebSocket-хаб
    │       ├── realtime_router.py   # /ws — единый endpoint
    │       ├── realtime_manager.py  # Список подключений, broadcast
    │       ├── realtime_channels.py # Список каналов (trades, signals, logs, …)
    │       └── realtime_schemas.py  # Формат событий
    │
    ├── integrations/                # Адаптеры к внешним системам бота
    │   ├── __init__.py
    │   ├── integration_bot_bridge.py    # Чтение состояния бота: либо БД, либо файлы
    │   ├── integration_systemd.py       # Обёртка над systemctl/journalctl (используется control + logs)
    │   ├── integration_solana_rpc.py    # Баланс кошелька (для экрана Solana)
    │   ├── integration_dexscreener.py   # Тестовые запросы со страницы Sources
    │   └── integration_telegram_api.py  # Тестовая отправка сообщения подписчикам
    │
    ├── tasks/                       # Фоновые задачи (APScheduler / arq)
    │   ├── __init__.py
    │   ├── tasks_runner.py
    │   ├── tasks_health_probe.py    # Каждую минуту пингует источники
    │   └── tasks_subscriber_cleanup.py
    │
    └── tests/                       # Pytest
        ├── conftest.py
        ├── test_auth_login.py
        ├── test_trades_listing.py
        ├── test_settings_update.py
        └── ...
```

### 3.1 Принципы именования файлов

| Правило | Пример |
|---------|--------|
| Внутри домена все файлы с префиксом домена | `trades_router.py`, `trades_models.py` |
| Внутри `core/` — префикс `core_` | `core_security.py` |
| Внутри `shared/` — префикс `shared_` | `shared_base_model.py` |
| Внутри `integrations/` — префикс `integration_` | `integration_systemd.py` |
| Без `__init__.py` с логикой | пустые файлы только для пакетов |

Это критично: при глобальном поиске по проекту имя файла однозначно указывает на свой домен. Никогда не существует двух файлов с именем `service.py` — есть `auth_service.py` и `trades_service.py`.

### 3.2 Принципы именования таблиц БД

Префикс домена + множественное число: `auth_users`, `trades_positions`, `signals_decisions`, `settings_config_entries`. Это устраняет коллизии и сразу показывает принадлежность.

---

## 4. Анатомия одного домена (на примере `trades/`)

Все домены устроены одинаково. Это даёт предсказуемость.

```
trades/
├── trades_router.py        # FastAPI APIRouter, только endpoints + Depends
├── trades_service.py       # Бизнес-логика. Только сюда "ходит" router.
├── trades_repository.py    # Запросы к БД (SQLAlchemy). Только сюда ходит service.
├── trades_models.py        # ORM-модели (Base subclass).
├── trades_schemas.py       # Pydantic-схемы запросов/ответов.
├── trades_calculator.py    # Чистые функции (P&L, win-rate). Без БД.
└── trades_exceptions.py    # Доменные исключения (TradeNotFoundError…).
```

**Поток данных**: `Router → Service → Repository → DB`. Обратно: `DB → Repository → Service (DTO) → Router (Pydantic) → JSON`.

Сервис **никогда** не импортирует чужие репозитории. Если домену `dashboard` нужны метрики из `trades`, он вызывает `TradesService.get_summary()` — публичный метод чужого сервиса.

---

## 5. Карта эндпоинтов API

Все приватные эндпоинты под префиксом `/api/v1` и требуют JWT (кроме `/auth/login`, `/auth/refresh`, `/health/live`).

### 5.1 Авторизация (`/api/v1/auth`)

| Метод | Путь | Описание |
|-------|------|----------|
| POST | `/auth/login` | Логин по `username` + `password` → access+refresh tokens |
| POST | `/auth/refresh` | Обновление access по refresh |
| POST | `/auth/logout` | Отзыв refresh-токена |
| POST | `/auth/telegram-init` | Старт Telegram Login Widget (выдаёт challenge) |
| POST | `/auth/telegram-verify` | Верификация подписи Telegram → выдача JWT |
| GET | `/auth/me` | Текущий пользователь |
| POST | `/auth/me/password` | Смена своего пароля |
| POST | `/auth/2fa/enable` | Включение TOTP |
| POST | `/auth/2fa/verify` | Проверка кода TOTP |

### 5.2 Дашборд (`/api/v1/dashboard`)

| Метод | Путь | Описание |
|-------|------|----------|
| GET | `/dashboard/kpi` | Общий P&L, win-rate, открытые позиции, бюджет |
| GET | `/dashboard/active-trades` | Срез открытых сделок (top-N) |
| GET | `/dashboard/recent-signals` | Последние N сигналов |
| GET | `/dashboard/pnl-series` | Кумулятивный P&L (range: 24h/7d/30d/all) |
| GET | `/dashboard/action-distribution` | Распределение AI-решений (BUY/WATCH/SKIP) |
| GET | `/dashboard/sources-status` | Сводка статусов источников |

### 5.3 Сделки (`/api/v1/trades`)

| Метод | Путь | Описание |
|-------|------|----------|
| GET | `/trades` | Список (фильтр status=open/closed, sort, page) |
| GET | `/trades/{id}` | Детали сделки + AI-анализ + события |
| GET | `/trades/{id}/events` | Хронология (entry / partial_tp / exit / …) |
| POST | `/trades/{id}/close` | Ручное закрытие (kicks бот через Redis-команду) |
| GET | `/trades/export` | CSV (params: from, to, status) |

### 5.4 Сигналы (`/api/v1/signals`)

| Метод | Путь | Описание |
|-------|------|----------|
| GET | `/signals` | Список AI-решений (фильтры: action, score range, risk, period) |
| GET | `/signals/{id}` | Полный JSON Claude + метрики токена + что было дальше |
| POST | `/signals/test` | Прогнать тестовый адрес через текущий промпт (без покупки) |

### 5.5 Источники (`/api/v1/sources`)

| Метод | Путь | Описание |
|-------|------|----------|
| GET | `/sources` | Все источники + статус |
| GET | `/sources/{name}/pings` | История пингов (для sparkline latency) |
| POST | `/sources/{name}/probe` | Принудительный тестовый запрос |
| GET | `/sources/dexscreener/recent-requests` | Последние 20 запросов |
| GET | `/sources/ai/usage` | Токены и стоимость за день |

### 5.6 Настройки (`/api/v1/settings`)

| Метод | Путь | Описание |
|-------|------|----------|
| GET | `/settings/strategy` | Все параметры группы Strategy |
| PUT | `/settings/strategy` | Применить изменения |
| GET | `/settings/ai` | Настройки AI |
| PUT | `/settings/ai` | Применить |
| GET | `/settings/ai/prompt` | Текущий системный промпт |
| PUT | `/settings/ai/prompt` | Сохранить новую версию (старая в истории) |
| GET | `/settings/ai/prompt/versions` | История версий промпта |
| POST | `/settings/ai/prompt/rollback/{version_id}` | Откат |
| GET / PUT | `/settings/sources` | Источники (DexScreener / PumpFun / Telegram / Reddit) |
| GET / PUT | `/settings/notifier` | Telegram-нотификатор |
| POST | `/settings/notifier/test` | Тестовое сообщение |
| GET / PUT | `/settings/solana` | Кошелёк, RPC. PUT приватного ключа — отдельный confirm-flow. |
| GET / PUT | `/settings/system` | Уровень логов, таймзона, тема, язык |
| POST | `/settings/apply` | Применить все pending changes (рестарт бота если требуется) |

### 5.7 Подписчики (`/api/v1/subscribers`)

| Метод | Путь | Описание |
|-------|------|----------|
| GET | `/subscribers` | Список + фильтры |
| DELETE | `/subscribers/{chat_id}` | Удалить подписчика |
| PATCH | `/subscribers/{chat_id}` | Включить/выключить уведомления |
| POST | `/subscribers/broadcast` | Массовая рассылка |
| GET | `/subscribers/broadcast/{id}` | Статус рассылки (доставлено / failed) |
| GET | `/subscribers/stats` | Сводная статистика |

### 5.8 Логи (`/api/v1/logs`)

| Метод | Путь | Описание |
|-------|------|----------|
| GET | `/logs` | Постранично, фильтры: level, since, until, q |
| GET | `/logs/download` | Экспорт за период (txt/json) |
| WS | `/logs/stream` | Tail в реальном времени |

### 5.9 Управление сервисом (`/api/v1/control`)

| Метод | Путь | Описание |
|-------|------|----------|
| GET | `/control/status` | Статус systemd, uptime, версия, ресурсы |
| POST | `/control/start` | Старт |
| POST | `/control/stop` | Стоп (с подтверждением + предупреждение об открытых позициях) |
| POST | `/control/restart` | Перезапуск |
| POST | `/control/git-pull` | Обновление кода (с откатом при ошибке pip install) |
| GET | `/control/git-status` | Текущая ветка, последний коммит, dirty? |
| GET | `/control/health` | Health-check всех зависимостей |
| GET | `/control/actions` | История действий (кто что когда) |

### 5.10 Realtime (`/api/v1/realtime`)

| Метод | Путь | Описание |
|-------|------|----------|
| WS | `/ws` | Единая точка для push-событий. Клиент подписывается на каналы (subscribe message). |

Каналы:
- `trades.opened`, `trades.updated`, `trades.closed`
- `signals.created`
- `sources.health`
- `logs.stream` (с фильтром по уровню)
- `bot.status`

### 5.11 Health (`/api/v1/health`) — **публичный, без JWT**

| Метод | Путь | Описание |
|-------|------|----------|
| GET | `/health/live` | Liveness probe |
| GET | `/health/ready` | Readiness (БД + Redis доступны) |

---

## 6. Авторизация

### 6.1 Требования

- Один оператор по умолчанию, но архитектура позволяет несколько.
- Логин/пароль (обязательно) + Telegram Login Widget (опционально).
- 2FA (TOTP) — опционально.
- JWT: short-lived **access** (15 минут) + long-lived **refresh** (30 дней).
- Refresh-токены хранятся в БД (можно отозвать).
- Аудит всех попыток входа (успех/провал, IP, UA).
- Rate-limit на `/auth/login` (5 попыток в 5 минут на IP).

### 6.2 Поток `password login`

```
1. POST /auth/login { username, password, totp_code? }
   ├─ AuthService.authenticate(username, password)
   │   ├─ AuthRepository.get_user_by_username
   │   ├─ verify_password(plain, user.password_hash)   # argon2
   │   ├─ if user.totp_enabled: verify_totp(totp_code)
   │   └─ raise InvalidCredentials / TwoFactorRequired
   ├─ AuthService.issue_tokens(user)
   │   ├─ access  = jwt.encode({sub, role, exp=15min})
   │   ├─ refresh = jwt.encode({sub, jti, exp=30d})
   │   └─ AuthRepository.save_refresh_token(jti, user_id, ip, ua)
   ├─ AuditService.write("auth.login.success", user_id, ip)
   └─ Response { access_token, refresh_token, user }
```

### 6.3 Поток `refresh`

```
POST /auth/refresh { refresh_token }
  ├─ decode jwt → check signature, exp
  ├─ AuthRepository.get_refresh_token_by_jti(jti)
  │   ├─ if not found / revoked → 401
  │   └─ rotate: revoke old, issue new pair (refresh rotation)
  └─ Response { access_token, refresh_token }
```

### 6.4 Поток `Telegram OAuth`

```
1. POST /auth/telegram-init       → возвращает {bot_id, origin}
2. (фронт показывает виджет login.telegram.org)
3. POST /auth/telegram-verify     → принимает {id, first_name, username, auth_date, hash}
   ├─ Проверяем HMAC по нашему bot_token (стандартный механизм Telegram)
   ├─ Если user.telegram_id уже привязан — авторизуем его
   ├─ Иначе создаём связку
   └─ Issue tokens (как в password flow)
```

### 6.5 Защита эндпоинтов

`api_dependencies.py` экспортирует:

```python
get_current_user        # обязательная авторизация
get_current_admin       # role=admin
get_optional_user       # для публичных эндпоинтов с расширенным доступом
```

Каждый router в нужных местах:

```python
@router.get("/", dependencies=[Depends(get_current_user)])
async def list_trades(...): ...
```

### 6.6 Шифрование секретов в БД

Поля `solana.private_key`, `notifier.bot_token`, `analyzer.anthropic_api_key` хранятся в таблице `settings_config_entries` зашифрованными через **Fernet** (AES-128 + HMAC). Ключ шифрования (`APP_ENCRYPTION_KEY`) в env, не в БД.

При выдаче во фронт значение никогда не показывается в plain text — только маска `sk-***...***74a3` и метаданные (когда задан, кем).

---

## 7. База данных

### 7.1 Общие правила

- PostgreSQL 15+.
- SQLAlchemy 2 (async, `AsyncSession`).
- Все таблицы наследуют `SharedBaseModel` → `id (uuid)`, `created_at`, `updated_at`.
- Префиксы по домену.
- Миграции через **Alembic** (одна папка `alembic/versions`, миграции автогенерируются из ORM).
- Денормализация — точечная (только там где нужно для UI), без преждевременной оптимизации.

### 7.2 Перечень таблиц

#### 7.2.1 Auth (домен `auth`)

##### `auth_users`
| Колонка | Тип | Описание |
|---------|-----|----------|
| `id` | UUID PK | |
| `username` | VARCHAR(64) UNIQUE | |
| `email` | VARCHAR(255) NULL UNIQUE | |
| `password_hash` | VARCHAR(255) | argon2 |
| `role` | ENUM('admin','operator','readonly') | |
| `telegram_id` | BIGINT NULL UNIQUE | для Telegram OAuth |
| `telegram_username` | VARCHAR(64) NULL | |
| `totp_secret` | VARCHAR(64) NULL | base32, шифруется |
| `totp_enabled` | BOOLEAN DEFAULT false | |
| `is_active` | BOOLEAN DEFAULT true | |
| `last_login_at` | TIMESTAMPTZ NULL | |
| `created_at`, `updated_at` | TIMESTAMPTZ | |

##### `auth_refresh_tokens`
| Колонка | Тип | Описание |
|---------|-----|----------|
| `id` | UUID PK | |
| `jti` | VARCHAR(64) UNIQUE | id токена в JWT |
| `user_id` | UUID FK→auth_users | |
| `issued_at` | TIMESTAMPTZ | |
| `expires_at` | TIMESTAMPTZ | |
| `revoked_at` | TIMESTAMPTZ NULL | |
| `replaced_by_jti` | VARCHAR(64) NULL | для rotation |
| `ip_address` | INET | |
| `user_agent` | TEXT | |

##### `auth_login_attempts`
| Колонка | Тип |
|---------|-----|
| `id` | UUID PK |
| `username_attempted` | VARCHAR(64) |
| `success` | BOOLEAN |
| `failure_reason` | VARCHAR(64) NULL (`bad_password` / `2fa_failed` / `disabled`) |
| `ip_address` | INET |
| `user_agent` | TEXT |
| `created_at` | TIMESTAMPTZ |

#### 7.2.2 Trades (домен `trades`)

##### `trades_positions`
| Колонка | Тип | Описание |
|---------|-----|----------|
| `id` | UUID PK | |
| `token_address` | VARCHAR(64) | mint Solana |
| `token_symbol` | VARCHAR(32) | |
| `token_name` | VARCHAR(128) | |
| `chain` | VARCHAR(16) DEFAULT 'solana' | |
| `pair_address` | VARCHAR(64) NULL | |
| `entry_price_usd` | NUMERIC(38, 18) | |
| `entry_amount_usd` | NUMERIC(20, 8) | сколько вложили |
| `entry_token_amount` | NUMERIC(38, 8) | сколько токенов получили |
| `current_price_usd` | NUMERIC(38, 18) | обновляется ботом |
| `highest_price_usd` | NUMERIC(38, 18) | для trailing stop |
| `partial_tp_taken` | BOOLEAN DEFAULT false | сняли ли 50% |
| `tokens_remaining` | NUMERIC(38, 8) | сколько ещё в позиции |
| `realized_pnl_usd` | NUMERIC(20, 8) DEFAULT 0 | накопленный фикс |
| `unrealized_pnl_usd` | NUMERIC(20, 8) DEFAULT 0 | mark-to-market |
| `status` | ENUM('open','closed_tp','closed_sl','closed_trailing','closed_manual','failed') | |
| `entry_signal_id` | UUID FK→signals_decisions NULL | какой сигнал породил |
| `exit_reason` | VARCHAR(64) NULL | |
| `entry_tx_signature` | VARCHAR(128) NULL | Solana tx |
| `exit_tx_signature` | VARCHAR(128) NULL | |
| `is_dry_run` | BOOLEAN | |
| `opened_at` | TIMESTAMPTZ | |
| `closed_at` | TIMESTAMPTZ NULL | |
| `created_at`, `updated_at` | TIMESTAMPTZ | |

Индексы: `(status, opened_at DESC)`, `(token_address)`.

##### `trades_events`
Хронология событий по позиции.

| Колонка | Тип |
|---------|-----|
| `id` | UUID PK |
| `position_id` | UUID FK→trades_positions |
| `event_type` | ENUM('entry','partial_tp','take_profit','stop_loss','trailing_stop','manual_close','price_update') |
| `price_usd` | NUMERIC(38, 18) |
| `amount_token` | NUMERIC(38, 8) NULL |
| `amount_usd` | NUMERIC(20, 8) NULL |
| `pnl_usd` | NUMERIC(20, 8) NULL |
| `tx_signature` | VARCHAR(128) NULL |
| `payload` | JSONB | произвольные доп. данные |
| `created_at` | TIMESTAMPTZ |

#### 7.2.3 Signals (домен `signals`)

##### `signals_decisions`
| Колонка | Тип |
|---------|-----|
| `id` | UUID PK |
| `token_address` | VARCHAR(64) |
| `token_symbol` | VARCHAR(32) |
| `token_age_minutes` | NUMERIC(10, 2) |
| `analyzed_at` | TIMESTAMPTZ |
| `ai_action` | ENUM('BUY','WATCH','SKIP') |
| `ai_score` | NUMERIC(4, 3) |
| `ai_confidence` | NUMERIC(4, 3) |
| `ai_risk_level` | ENUM('LOW','MEDIUM','HIGH','EXTREME') |
| `ai_scam_probability` | NUMERIC(4, 3) |
| `ai_reasoning` | TEXT |
| `ai_red_flags` | TEXT[] |
| `ai_green_flags` | TEXT[] |
| `ai_raw_response` | JSONB | весь JSON Claude |
| `ai_prompt_version_id` | UUID FK→settings_ai_prompt_versions NULL |
| `bot_decision` | ENUM('BUY_EXECUTED','SKIP_BY_FILTER','SKIP_BY_BUDGET','SKIP_BY_COOLDOWN','SKIP_BY_AI') |
| `bot_decision_reason` | VARCHAR(255) NULL |
| `linked_position_id` | UUID FK→trades_positions NULL |
| `created_at` | TIMESTAMPTZ |

Индексы: `(analyzed_at DESC)`, `(token_address)`, `(ai_action, ai_score)`.

##### `signals_token_snapshots`
Метрики токена в момент анализа (что именно отправили в Claude).

| Колонка | Тип |
|---------|-----|
| `id` | UUID PK |
| `decision_id` | UUID FK→signals_decisions UNIQUE |
| `liquidity_usd` | NUMERIC(20, 2) |
| `volume_5m_usd` | NUMERIC(20, 2) |
| `volume_1h_usd` | NUMERIC(20, 2) |
| `volume_24h_usd` | NUMERIC(20, 2) |
| `txns_5m_buys` | INTEGER |
| `txns_5m_sells` | INTEGER |
| `txns_24h_buys` | INTEGER |
| `txns_24h_sells` | INTEGER |
| `buy_sell_ratio_24h` | NUMERIC(10, 3) |
| `holders_count` | INTEGER NULL |
| `price_change_5m` | NUMERIC(10, 2) |
| `price_change_1h` | NUMERIC(10, 2) |
| `price_change_24h` | NUMERIC(10, 2) |
| `pair_created_at` | TIMESTAMPTZ |
| `mentions_telegram` | INTEGER DEFAULT 0 |
| `mentions_reddit` | INTEGER DEFAULT 0 |
| `raw_metrics` | JSONB | сырьё с DexScreener |

#### 7.2.4 Sources (домен `sources`)

##### `sources_health_pings`
| Колонка | Тип |
|---------|-----|
| `id` | BIGSERIAL PK |
| `source_name` | ENUM('dexscreener','pumpfun','telegram_parser','reddit','ai_proxy','solana_rpc') |
| `is_ok` | BOOLEAN |
| `latency_ms` | INTEGER NULL |
| `status_code` | INTEGER NULL |
| `error_message` | TEXT NULL |
| `created_at` | TIMESTAMPTZ |

Партиционирование по `created_at` (по неделям) — таблица будет расти.

##### `sources_usage_stats`
Дневные счётчики (агрегаты).

| Колонка | Тип |
|---------|-----|
| `id` | UUID PK |
| `source_name` | VARCHAR(32) |
| `day` | DATE |
| `requests_total` | INTEGER |
| `requests_failed` | INTEGER |
| `tokens_consumed` | INTEGER NULL | для AI |
| `cost_usd` | NUMERIC(10, 4) NULL | для AI |
| UNIQUE (`source_name`, `day`) | | |

#### 7.2.5 Settings (домен `settings`)

##### `settings_config_entries`
Все настройки в формате key-value, типизированные.

| Колонка | Тип |
|---------|-----|
| `id` | UUID PK |
| `key` | VARCHAR(128) UNIQUE | пример: `strategy.max_token_age_hours` |
| `category` | ENUM('strategy','ai','sources','notifier','solana','system') |
| `value_type` | ENUM('string','number','boolean','json','secret') |
| `value` | TEXT | для secret — Fernet-зашифровано |
| `default_value` | TEXT | |
| `description` | TEXT | |
| `requires_restart` | BOOLEAN DEFAULT false | |
| `is_secret` | BOOLEAN DEFAULT false | при показе → маска |
| `updated_by_user_id` | UUID FK→auth_users NULL | |

##### `settings_config_versions`
Снимок всех значений после каждого `apply`.

| Колонка | Тип |
|---------|-----|
| `id` | UUID PK |
| `version_number` | INTEGER AUTO_INCREMENT (sequence) |
| `snapshot` | JSONB | { key: value, … } |
| `comment` | TEXT NULL | |
| `applied_by_user_id` | UUID FK→auth_users |
| `created_at` | TIMESTAMPTZ |

##### `settings_ai_prompt_versions`
Истори системного промпта (для отката).

| Колонка | Тип |
|---------|-----|
| `id` | UUID PK |
| `version_number` | INTEGER |
| `system_prompt` | TEXT |
| `user_prompt_template` | TEXT |
| `model_name` | VARCHAR(128) |
| `is_active` | BOOLEAN | один активный |
| `created_by_user_id` | UUID FK→auth_users |
| `created_at` | TIMESTAMPTZ |

#### 7.2.6 Subscribers (домен `subscribers`)

##### `subscribers_telegram`
| Колонка | Тип |
|---------|-----|
| `id` | UUID PK |
| `chat_id` | BIGINT UNIQUE |
| `username` | VARCHAR(64) NULL |
| `first_name` | VARCHAR(128) NULL |
| `last_name` | VARCHAR(128) NULL |
| `language_code` | VARCHAR(8) NULL |
| `is_admin` | BOOLEAN DEFAULT false | получает ошибки |
| `is_blocked_by_user` | BOOLEAN DEFAULT false | поймали 403 |
| `notifications_enabled` | BOOLEAN DEFAULT true | |
| `subscribed_at` | TIMESTAMPTZ | |
| `last_message_at` | TIMESTAMPTZ NULL | |
| `last_seen_at` | TIMESTAMPTZ NULL | |

##### `subscribers_broadcast_messages`
| Колонка | Тип |
|---------|-----|
| `id` | UUID PK |
| `text` | TEXT |
| `created_by_user_id` | UUID FK→auth_users |
| `recipients_total` | INTEGER |
| `recipients_delivered` | INTEGER DEFAULT 0 |
| `recipients_failed` | INTEGER DEFAULT 0 |
| `status` | ENUM('queued','sending','done','partial_failure','failed') |
| `started_at` | TIMESTAMPTZ NULL |
| `finished_at` | TIMESTAMPTZ NULL |
| `created_at` | TIMESTAMPTZ |

##### `subscribers_broadcast_deliveries`
| Колонка | Тип |
|---------|-----|
| `id` | UUID PK |
| `broadcast_id` | UUID FK→subscribers_broadcast_messages |
| `chat_id` | BIGINT |
| `delivered` | BOOLEAN |
| `error_code` | VARCHAR(32) NULL |
| `error_message` | TEXT NULL |
| `created_at` | TIMESTAMPTZ |

#### 7.2.7 Control (домен `control`)

##### `control_service_actions`
Лог управления сервисом.

| Колонка | Тип |
|---------|-----|
| `id` | UUID PK |
| `action` | ENUM('start','stop','restart','git_pull','reload_config') |
| `initiated_by_user_id` | UUID FK→auth_users NULL | NULL — авто |
| `result` | ENUM('success','failure','partial') |
| `output` | TEXT | stdout/stderr |
| `duration_ms` | INTEGER |
| `created_at` | TIMESTAMPTZ |

#### 7.2.8 Audit (домен `audit`)

##### `audit_log_entries`
Cross-cutting лог любых действий пользователя.

| Колонка | Тип |
|---------|-----|
| `id` | UUID PK |
| `user_id` | UUID FK→auth_users NULL |
| `action` | VARCHAR(128) | пример: `settings.strategy.update` |
| `entity_type` | VARCHAR(64) NULL | пример: `trade`, `subscriber` |
| `entity_id` | VARCHAR(64) NULL | |
| `payload_before` | JSONB NULL | до изменения |
| `payload_after` | JSONB NULL | после |
| `ip_address` | INET NULL | |
| `user_agent` | TEXT NULL | |
| `created_at` | TIMESTAMPTZ | |

Индексы: `(user_id, created_at DESC)`, `(action, created_at DESC)`, `(entity_type, entity_id)`.

### 7.3 Связи (диаграмма «на словах»)

```
auth_users 1—∞ auth_refresh_tokens
auth_users 1—∞ audit_log_entries
auth_users 1—∞ control_service_actions
auth_users 1—∞ settings_config_versions

signals_decisions 1—1 signals_token_snapshots
signals_decisions 1—0..1 trades_positions  (linked_position_id)

trades_positions 1—∞ trades_events

settings_ai_prompt_versions 1—∞ signals_decisions  (ai_prompt_version_id)

subscribers_broadcast_messages 1—∞ subscribers_broadcast_deliveries
```

### 7.4 Миграция с JSON

Бот сейчас пишет в `data/trades.json` и `data/subscribers.json`. Переход:

1. Скрипт `backend/scripts/migrate_json_to_db.py` читает оба JSON и заливает в новые таблицы.
2. В коде бота (`src/utils/db.py`) меняем backend хранилища на SQLAlchemy (через тот же async-engine, импорт из `backend.app.core.core_database`).
3. `data/*.json` оставляем как backup до полной миграции.

---

## 8. Реалтайм через WebSocket

### 8.1 Архитектура

- Бот пишет в БД и публикует событие в Redis: `PUBLISH events:trades '{"type":"opened","payload":{…}}'`.
- Бэкенд держит подписчика на каналы Redis (`events:*`).
- При получении события `RealtimeManager` рассылает его всем подключённым WS-клиентам, которые подписаны на соответствующий канал.

### 8.2 Каналы и формат

```json
// от клиента к серверу
{ "op": "subscribe", "channels": ["trades", "signals", "logs.warning"] }
{ "op": "unsubscribe", "channels": ["logs.warning"] }
{ "op": "ping" }

// от сервера к клиенту
{ "channel": "trades", "type": "opened",  "payload": { … }, "ts": "..." }
{ "channel": "trades", "type": "updated", "payload": { id, current_price_usd, unrealized_pnl_usd }, "ts": "..." }
{ "channel": "trades", "type": "closed",  "payload": { … }, "ts": "..." }
{ "channel": "signals","type": "created", "payload": { … }, "ts": "..." }
{ "channel": "logs",   "type": "line",    "payload": { level, message, module }, "ts": "..." }
{ "channel": "bot",    "type": "status",  "payload": { state: "running"|"stopped"|"error" }, "ts": "..." }
```

JWT передаётся в query (`?access_token=...`) или в первом сообщении после connect.

---

## 9. Управление сервисом

`control_service.py` — обёртка над `systemctl` через subprocess. Команды выполняются синхронно с таймаутом, результат пишется в `control_service_actions`.

**Безопасность**: `crypto-api` запускается под отдельным юзером (`crypto-api`), у которого через `sudoers` разрешено только три команды:

```
crypto-api ALL=(root) NOPASSWD: /bin/systemctl start crypto-bot
crypto-api ALL=(root) NOPASSWD: /bin/systemctl stop crypto-bot
crypto-api ALL=(root) NOPASSWD: /bin/systemctl restart crypto-bot
```

Никаких других sudo-операций. `git pull` выполняется от имени `crypto-api` в каталоге, где у него есть право записи (`/home/crypto_bot`), без sudo.

---

## 10. Кеширование (Redis)

| Ключ | TTL | Назначение |
|------|-----|------------|
| `cache:dashboard:kpi:{user_id}` | 10 сек | Тяжёлая агрегация |
| `cache:dashboard:pnl_series:{range}` | 30 сек | |
| `cache:sources:health` | 15 сек | |
| `cache:control:status` | 5 сек | systemctl is-active вызывается часто |
| `lock:control:{action}` | 30 сек | Не даём дважды кликнуть «Рестарт» |
| `ratelimit:auth:login:{ip}` | 5 мин | 5 попыток |

---

## 11. Поток жизни конфига

Сейчас конфиг живёт в `config.yaml`. Хочется править его из веба — при этом бот должен подхватывать изменения.

### 11.1 Источник правды

После миграции — БД (`settings_config_entries`). YAML-файл становится **снимком** для read-only нужд (бэкап, дев-режим).

### 11.2 Сценарий правки

```
1. Юзер меняет порог в UI → PUT /settings/strategy { min_volume_24h_usd: 9000 }
2. settings_service.update() :
     ├─ валидирует (settings_validators.py)
     ├─ пишет в settings_config_entries
     ├─ пишет в audit_log_entries
     ├─ если хоть одно поле имеет requires_restart=true → возвращает needs_restart=true
     └─ публикует событие в Redis: events:config { keys_changed: [...] }
3. Бот слушает events:config :
     ├─ если все ключи hot-reloadable → перечитывает БД и применяет
     └─ если есть restart-only → пишет warning в логи; ждёт `systemctl restart`
4. Если juser хочет применить сразу — POST /settings/apply :
     └─ вызывает control_service.restart_bot()
```

### 11.3 Совместимость со старым ботом

Пока бот не переписан под чтение из БД, оставляем мост: после `update` бэкенд **также** пишет в `config.yaml` через `settings_yaml_sync.py`. Бот по-прежнему читает YAML на старте. Это переходное решение на 1-2 итерации.

---

## 12. Логи

### 12.1 Источники

- `journalctl -u crypto-bot` — логи бота.
- `journalctl -u crypto-api` — логи самого API.

### 12.2 Эндпоинт

`GET /logs?service=bot|api&level=...&since=...&until=...&q=...&limit=...`
`logs_service.read()` запускает `journalctl -u <unit> --output=json --since=...` и стримит JSON-строки.

### 12.3 Стрим

`WS /logs/stream` поднимает `journalctl -fu <unit> --output=json` как процесс и пишет каждую строку клиенту через `LogsStreamer`. Фильтрация по уровню — на стороне сервера до отправки.

---

## 13. Фоновые задачи

`tasks/tasks_runner.py` использует **APScheduler** (или `arq`). Расписание:

| Задача | Расписание | Что делает |
|--------|-----------|------------|
| `tasks_health_probe` | каждую минуту | Пингует все источники → `sources_health_pings` |
| `tasks_subscriber_cleanup` | раз в час | Помечает `is_blocked_by_user` тех, кто давно даёт 403 |
| `tasks_aggregate_usage_stats` | в 00:05 каждый день | Агрегирует ходы за прошедшие сутки в `sources_usage_stats` |
| `tasks_refresh_token_gc` | каждые 6 часов | Удаляет протухшие refresh tokens |
| `tasks_audit_log_retention` | раз в неделю | Чистит audit старше 180 дней |

---

## 14. Конфигурация бэкенда (env)

Файл `/home/crypto_bot/backend/.env` (gitignored):

```bash
# Окружение
APP_ENV=production              # development | production
APP_DEBUG=false
APP_HOST=0.0.0.0
APP_PORT=8000

# Безопасность
APP_SECRET_KEY=...              # для подписи JWT (HS256) или RSA private path
APP_JWT_ALGORITHM=HS256
APP_ACCESS_TOKEN_TTL_MIN=15
APP_REFRESH_TOKEN_TTL_DAYS=30
APP_ENCRYPTION_KEY=...          # Fernet key для секретов в БД

# CORS
APP_CORS_ORIGINS=https://panel.example.com

# БД
DATABASE_URL=postgresql+asyncpg://crypto:pass@localhost:5432/crypto_bot

# Redis
REDIS_URL=redis://localhost:6379/0

# Связь с ботом
BOT_PROJECT_ROOT=/home/crypto_bot
BOT_SERVICE_NAME=crypto-bot
BOT_CONFIG_YAML=/home/crypto_bot/config.yaml

# Telegram OAuth (опционально)
TELEGRAM_LOGIN_BOT_TOKEN=...    # отдельный бот для Login Widget или тот же что нотификатор
TELEGRAM_LOGIN_BOT_ID=...

# Лимиты
APP_RATE_LIMIT_LOGIN=5/5min
```

---

## 15. Развёртывание

### 15.1 systemd unit

`/etc/systemd/system/crypto-api.service`:

```ini
[Unit]
Description=Crypto Bot Web API
After=network.target postgresql.service redis.service
Wants=postgresql.service redis.service

[Service]
Type=simple
User=crypto-api
Group=crypto-api
WorkingDirectory=/home/crypto_bot/backend
EnvironmentFile=/home/crypto_bot/backend/.env
ExecStart=/home/crypto_bot/backend/venv/bin/uvicorn app.main_asgi:app --host 0.0.0.0 --port 8000 --workers 2
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Управление и логи — как у `crypto-bot` (`systemctl`, `journalctl`).

### 15.2 Reverse proxy

Nginx перед API:
- TLS-терминация
- `/api/` → `127.0.0.1:8000`
- `/ws` → `127.0.0.1:8000` (с upgrade)
- `/` → статика фронта (Next.js build / Nuxt build)

---

## 16. Чек-лист, что должно работать после развёртывания

- [ ] `crypto-bot` пишет сделки и сигналы в PostgreSQL.
- [ ] `crypto-api` запущен под отдельным юзером с минимальными sudo-правами.
- [ ] `/api/v1/auth/login` выдаёт JWT.
- [ ] WebSocket пушит события `trades.opened` / `signals.created` в браузер.
- [ ] Изменение настройки в UI → бот применяет hot-reload или показывает «требуется рестарт».
- [ ] Журнал действий пишется в `audit_log_entries`.
- [ ] Все секреты в БД зашифрованы.
- [ ] Логи `journalctl` стримятся в браузер.
- [ ] `git pull` из UI обновляет код и перезапускает бота.
- [ ] Алармы об ошибках бота уходят в Telegram (как раньше).

---

## 17. Глоссарий

- **Domain (модуль)** — самостоятельная функциональная область, соответствующая разделу сайта.
- **Hot-reloadable setting** — настройка, которая применяется без рестарта бота.
- **Restart-only setting** — требует перезапуска (`SOLANA_PRIVATE_KEY`, `BOT_TOKEN`, итп).
- **Snapshot** — слепок токена, отправленный в Claude (метрики на момент решения).
- **Decision** — решение AI + последующее решение бота (купил / не купил и почему).
- **Position** — открытая или закрытая сделка.
- **Event** — атомарное событие на жизненном цикле позиции.

---

**Конец документа.**
