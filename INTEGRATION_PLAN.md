# План интеграции бота и фронтенда

> Живой документ. Идём сверху вниз. Каждая задача отмечается `[x]` после выполнения.
> Источник правды по архитектуре — `BACKEND_ARCHITECTURE.md`.
> Источник правды по UI — `FRONTEND_TZ.md`.

**Текущее состояние:**
- Бот: работает в DRY RUN под `crypto-bot.service`, состояние в Postgres (БД), пишет события в Redis pub/sub.
- Фронт: запущен на `http://0.0.0.0:47821` под `crypto-bot-frontend.service`. Все 8 разделов — на реальных API. Адаптация под мобильный.
- Backend API: 11/11 доменов реализованы и работают, 64 эндпоинта.
- Осталось: production-деплой (Nginx + HTTPS), security-чеклист (тесты, проверка git-pull rollback).

---

## Этап 0 — Подготовка инфраструктуры

Это разовая работа, без неё ничего не поедет.

- [x] **0.1** Установить PostgreSQL 15+ и создать БД `crypto_bot`.
- [x] **0.2** Установить Redis (`apt-get install -y redis-server`), включить через `systemctl enable --now redis-server`.
- [x] **0.3** Создать системного пользователя `crypto-api` (без shell), от которого будет работать API.
- [x] **0.4** Дать `crypto-api` доступ только к нужным `systemctl`-операциям через sudoers.d.
- [x] **0.5** Дать `crypto-api` право на чтение/запись в `/home/crypto_bot/`.
- [x] **0.6** Сгенерировать секреты и сохранить в `.env`.

---

## Этап 1 — Скелет бэкенда

- [x] **1.1** Создать `/home/crypto_bot/backend/` с собственным `pyproject.toml`.
- [x] **1.2** Создать структуру каталогов согласно `BACKEND_ARCHITECTURE.md` §3.
- [x] **1.3** Реализовать `core/` (`core_database`, `core_redis`, `core_security`, `core_logging`, `core_event_bus`, `core_pagination`, `core_exceptions`, `core_middlewares`).
- [x] **1.4** Реализовать `shared/` (`shared_base_model`, `shared_base_schema`, `shared_base_repository`, `shared_enums`).
- [x] **1.5** Сделать `app/main_asgi.py` с lifespan, middlewares, CORS, exception handlers.
- [x] **1.6** Поднять Alembic, сделать первую миграцию.

---

## Этап 2 — База данных

- [x] **2.1** Создать ORM-модели по `BACKEND_ARCHITECTURE.md` §7.2:
  - [x] auth: `auth_users`, `auth_refresh_tokens`, `auth_login_attempts`
  - [x] trades: `trades_positions`, `trades_events`
  - [x] signals: `signals_decisions`, `signals_token_snapshots`
  - [x] sources: `sources_health_pings`, `sources_usage_stats`
  - [x] settings: `settings_config_entries`, `settings_config_versions`, `settings_ai_prompt_versions`
  - [x] subscribers: `subscribers_telegram`, `subscribers_broadcast_messages`, `subscribers_broadcast_deliveries`
  - [x] control: `control_service_actions`
  - [x] audit: `audit_log_entries`
- [x] **2.2** Сгенерировать первую боевую миграцию `alembic revision --autogenerate -m "initial"`.
- [x] **2.3** Применить (`alembic upgrade head`), убедиться что все таблицы есть.
- [x] **2.4** Скрипт `backend/scripts/migrate_json_to_db.py`.
- [x] **2.5** Прогнать миграцию JSON, оставить файлы как backup.

---

## Этап 3 — Авторизация (домен `auth`)

- [x] **3.1** `auth_models.py` (готов в этапе 2).
- [x] **3.2** `core_security`: argon2-хэширование паролей, JWT encode/decode (HS256), Fernet для секретов.
- [x] **3.3** `auth_repository`, `auth_service` (login/refresh-rotation/logout/me/change_password/2FA).
- [x] **3.4** `auth_router` со всеми эндпоинтами `/api/v1/auth/*`.
- [x] **3.5** `auth_dependencies` (`get_current_user`, `get_current_admin`).
- [x] **3.6** Rate-limit на `/auth/login` через Redis (5 попыток/5 мин).
- [x] **3.7** Сидинг: создать первого пользователя `admin` со случайным паролем, вывести в лог при первом старте.
- [ ] **3.8** Опционально — Telegram Login Widget (`telegram-init`/`telegram-verify`).
- [ ] **3.9** Опционально — TOTP (`pyotp`) для 2FA.
- [x] **3.10** Подключить middlewares: request-id, audit-логгер, error handler.

**Acceptance:** на фронте логин формой работает, JWT хранится, refresh-rotation работает, выход чистит сессию.

---

## Этап 4 — Бот пишет в БД

Главная завязка между ботом и API. Без этого фронт не увидит реальных данных.

- [x] **4.1** Добавить в `pyproject.toml` бота зависимости: `sqlalchemy>=2`, `asyncpg`. Поделиться async-engine с бэкендом.
- [x] **4.2** Переписать `src/utils/db.py`: вместо JSON работать с моделями `trades_positions` / `trades_events`. Сохранить тот же публичный API класса `Portfolio`, чтобы остальной код не сломался.
- [x] **4.3** В `_execute_buy` и в логике `_check_open_positions` писать события (`entry`, `partial_tp`, `take_profit`, `stop_loss`, `trailing_stop`).
- [x] **4.4** В `analyzer/sentiment.py` после анализа — писать `signals_decisions` + `signals_token_snapshots`. Сохранять и факт «бот купил / отказался + причина».
- [x] **4.5** В `notifier/telegram_bot.py` хранить подписчиков в `subscribers_telegram` вместо `data/subscribers.json` (с миграцией существующих).
- [x] **4.6** В `scrapers/dexscreener.py` — фоном писать `sources_health_pings` (ok/latency/code/error) при каждом запросе. Также пинги AI-прокси из `analyzer/sentiment.py`.
- [x] **4.7** Перезапустить бота, убедиться что данные текут в Postgres.

---

## Этап 5 — Бот публикует события в Redis

- [x] **5.1** Завести `event_publisher` — обёртка над `redis.Redis`. Каналы:
  - `events:trades` — `{type: opened|updated|closed, payload: {...}}`
  - `events:signals` — `{type: created, payload: {...}}`
  - `events:bot` — `{type: status, payload: {state}}`
- [x] **5.2** Дёрнуть `publish` из всех ключевых мест: вход в позицию, обновление цены, выход, новый сигнал, изменение статуса бота.
- [x] **5.3** Добавить ENV `REDIS_URL` в `crypto-bot.service` через `EnvironmentFile`.

---

## Этап 6 — Домены API (по одному, каждый — отдельный PR)

Каждый домен реализуется по шаблону «models → repository → service → schemas → router → подключение в `api_v1_router`».

- [x] **6.1** `dashboard` — агрегаты поверх trades/signals/sources. Кеш в Redis 10 сек.
- [x] **6.2** `trades` — list/detail/events/close/export.
- [x] **6.3** `signals` — list/detail/test (test реально дёргает Claude через текущий промпт).
- [x] **6.4** `sources` — статус, пинги, probe, AI usage.
- [x] **6.5** `subscribers` — list/delete/patch/broadcast.
- [x] **6.6** `settings`:
  - GET/PUT по группам (strategy/ai/sources/notifier/solana/system).
  - Версионирование промпта.
  - `apply` — публикует событие `events:config` в Redis. Бот слушает и hot-reload’ит то, что можно. Restart-only — возвращает `needs_restart=true`.
  - На переходный период — синхронизация в `config.yaml` (`settings_yaml_sync.py`).
- [x] **6.7** `control` — статус сервиса, start/stop/restart/git-pull/health, лог действий.
- [x] **6.8** `logs` — постраничное чтение `journalctl --output=json` + WS-стрим.
- [x] **6.9** `realtime` — единая `/ws`-точка, переподписка из Redis в WebSocket.
- [x] **6.10** `audit` — middleware пишет действия пользователя; `GET /audit` для админа.
- [x] **6.11** `health` — `/live` и `/ready`.

---

## Этап 7 — Деплой бэкенда

- [x] **7.1** `crypto-api.service` (по образцу из `BACKEND_ARCHITECTURE.md` §15.1):
  - User=crypto-api, EnvironmentFile=/home/crypto_bot/backend/.env
  - `uvicorn app.main_asgi:app --host 127.0.0.1 --port 8000 --workers 2`
- [ ] **7.2** Установить Nginx как reverse-proxy:
  - `/api/` → `127.0.0.1:8000`
  - `/ws` → `127.0.0.1:8000` (с `Upgrade`/`Connection`)
  - `/` → статика фронта (`/home/crypto_bot/frontend/dist`)
  - HTTPS через `certbot` (если есть домен).
- [ ] **7.3** Переключить фронт на production-сборку в systemd-юните (`vite preview` или nginx-статика). Dev-режим оставить как опцию.
- [x] **7.4** Smoke-тест: `/api/v1/health/ready` 200, `/api/v1/auth/login` отдаёт токен.

---

## Этап 8 — Финал фронтенда

Заменяем моки на реальные вызовы и доделываем недостающие экраны.

- [x] **8.1** `dashboard-view.tsx` — переписать на `dashboardApi` + `useAsync` + WS-обновления.
- [x] **8.2** Реализовать модули:
  - [x] `sources` (`sources_view`, `sources_card`, `sources_api`, `sources_types`)
  - [x] `settings` (`settings_view` + `settings_strategy_tab`, `settings_ai_tab`, `settings_sources_tab`, `settings_notifier_tab`, `settings_solana_tab`, `settings_system_tab`, `settings_field_row`, `settings_api`, `settings_types`)
  - [x] `subscribers` (`subscribers_view`, `subscribers_table`, `subscribers_broadcast_panel`, `subscribers_api`)
  - [x] `logs` (`logs_view`, `logs_stream`, `logs_filters`, `logs_api`)
  - [x] `control` (`control_view`, `control_actions_panel`, `control_system_info`, `control_health_check`, `control_actions_log`, `control_api`)
- [x] **8.3** Подключить `app_router` (хеш-роутер) — заменить `useState("dashboard")` на нормальный URL.
- [x] **8.4** Подключить `AuthProvider` + `AuthRouteGuard` в `App.tsx`. Topbar показывает текущего пользователя.
- [x] **8.5** Toast'ы при критичных операциях (старт/стоп/закрытие позиции/смена ключа).
- [x] **8.6** Адаптация под мобильный (sidebar в drawer, KPI в столбик, таблицы → карточки).

---

## Этап 9 — Безопасность и стабилизация

- [ ] **9.1** HTTPS обязателен в production (никаких токенов по http).
- [x] **9.2** Все секреты в БД зашифрованы, при возврате — маска.
- [x] **9.3** Rate-limit на `/auth/login` (готов в 3.6) и на `/control/*` (redis-lock 30 сек на каждое действие).
- [x] **9.4** CORS — только для фронта, без `*`.
- [x] **9.5** Audit-log пишется на каждое state-changing действие.
- [ ] **9.6** Юнит-тесты (pytest) на ключевые сервисы: auth, settings.apply, trades.close.
- [x] **9.7** Проверка на корректное поведение при остановленном боте: API не падает, отдаёт `bot.status=stopped`.
- [ ] **9.8** Проверка `git pull` через UI: rollback при ошибке `pip install`.

---

## Этап 10 — Что осталось «на потом»

Не блокирует запуск, но в плане держим:

- [ ] **10.1** Backtesting на исторических данных DexScreener.
- [ ] **10.2** Rug-check on-chain (mint/freeze authority, LP locked/burned).
- [ ] **10.3** X (Twitter) скрапер.
- [ ] **10.4** Adaptive thresholds на основе win-rate последних N сделок.
- [ ] **10.5** Multi-user поддержка (готова в схеме, в UI пока не используем).

---

## Зависимости и последовательность

```
0 — Инфра
   ├─→ 1 — Скелет бэка
   │      ├─→ 2 — БД и миграции
   │      │      ├─→ 3 — Авторизация
   │      │      └─→ 4 — Бот пишет в БД  ──┐
   │      │                                 │
   │      │                                 ▼
   │      └────────────────────────────→ 6 — Домены API
   │                                          ↑
   │                                          │
   └─→ 5 — Бот пишет в Redis ─────────────────┘
                ↓
              6.9 — Realtime
                ↓
              7 — Деплой
                ↓
              8 — Финал фронта
                ↓
              9 — Безопасность и стабилизация
```

Параллелить можно так: **3 (auth) и 4 (бот→БД)** идут одновременно после **2**.
**5 (Redis)** можно делать параллельно с **6**.
**8 (фронт)** упирается только в готовые эндпоинты соответствующих доменов — можно мигрировать постепенно, домен за доменом.

---

## Готовые DoD по этапам (Definition of Done)

| Этап | DoD |
|------|-----|
| 0 | `psql -d crypto_bot -c '\dt'` подключается, Redis отвечает на `PING`, пользователь `crypto-api` существует. |
| 1 | `uvicorn app.main_asgi:app` запускается, `/health/live` возвращает 200. |
| 2 | `alembic current` показывает свежий `head`, скрипт миграции JSON отработал без ошибок, в `trades_positions` лежат старые сделки. |
| 3 | `POST /auth/login` отдаёт токен, `GET /auth/me` работает, refresh ротируется. |
| 4 | Новые сделки бота сразу видны в `trades_positions`, новые сигналы в `signals_decisions`. |
| 5 | `redis-cli SUBSCRIBE events:*` ловит сообщения при работе бота. |
| 6 | Все эндпоинты из §5 архитектуры отвечают и возвращают данные. |
| 7 | https-домен показывает фронт, фронт делает запросы к API, всё работает end-to-end. |
| 8 | Все 8 экранов фронта работают на реальных данных, не на моках. |
| 9 | Прошёл security-чеклист (см. §9). |
