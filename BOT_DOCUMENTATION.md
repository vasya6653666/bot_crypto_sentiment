# Crypto Sentiment Bot — Полная документация

> AI-снайпер для свежих мемкоинов на Solana. Использует Claude AI для оценки токенов в первые минуты после запуска и автоматически торгует через Jupiter.

---

## 📦 Что внутри

```
/home/crypto_bot/
├── config.yaml                  # Активная конфигурация (с ключами)
├── config.yaml.example          # Шаблон без ключей
├── crypto-bot.service           # Юнит-файл systemd
├── pyproject.toml               # Зависимости и метаданные пакета
├── README.md                    # Базовый README репозитория
├── BOT_DOCUMENTATION.md         # Этот файл — полная документация
├── data/
│   ├── trades.json              # Все сделки (открытые + закрытые)
│   └── subscribers.json         # Подписчики Telegram-уведомлений
├── venv/                        # Виртуальное окружение Python 3.12
└── src/
    ├── main.py                  # Главный оркестратор (SentimentBot)
    ├── config.py                # Загрузка YAML + env vars
    ├── analyzer/
    │   └── sentiment.py         # Claude AI + промпт + парсинг ответа
    ├── scrapers/
    │   ├── dexscreener.py       # Свежие токены и метрики (основной источник)
    │   ├── pumpfun.py           # Pump.fun (отключён — Cloudflare)
    │   ├── reddit.py            # Reddit (отключён по умолчанию)
    │   └── telegram_scraper.py  # Telethon-парсер каналов (опц.)
    ├── notifier/
    │   └── telegram_bot.py      # Telegram-нотификатор для подписчиков
    ├── trader/
    │   └── jupiter.py           # Jupiter Aggregator для свопов на Solana
    └── utils/
        ├── db.py                # JSON-портфолио (Trade, Portfolio)
        └── logger.py            # Настройка логгера
```

---

## 🧠 Как работает бот

### Основной цикл (каждые 30 секунд)

1. **Проверка открытых позиций** (`_check_open_positions`)
   - По каждой открытой сделке тянем текущую цену с DexScreener
   - Обновляем максимум цены (для trailing stop)
   - Применяем правила выхода (см. ниже)

2. **Обнаружение токенов** (`_discover_tokens`)
   - Источник 1: `token-profiles/latest/v1` (свежие профили токенов)
   - Источник 2: `token-boosts/latest/v1` (boosted-токены)
   - Источник 3: `latest/dex/search?q=...` (поиск по SOL/USDC/pump)
   - Pump.fun отключён (Cloudflare блокирует серверные запросы)
   - Дедупликация и фильтрация по жёстким правилам

3. **Сбор сентимента** (`_gather_mentions`) — опционально
   - Telegram-каналы (если настроен Telethon)
   - Reddit subreddits (если включён)

4. **AI-анализ** (`SentimentAnalyzer.analyze_token`)
   - Каждый кандидат отправляется в Claude через прокси
   - Возвращает JSON: `score`, `action`, `confidence`, `risk_level`, `scam_probability`, `reasoning`, `red_flags`, `green_flags`

5. **Принятие решения** (комплексное, не один параметр)
   ```
   BUY если ВСЁ выполнено:
     ✓ AI говорит "BUY"
     ✓ score >= min_score_to_buy (0.72)
     ✓ confidence >= min_confidence (0.65)
     ✓ scam_probability <= max_scam_probability (0.45)
     ✓ risk_level != EXTREME (если block_extreme_risk=true)
   ```

6. **Покупка** (`_execute_buy`)
   - Реальная: через Jupiter (если задан `SOLANA_PRIVATE_KEY`)
   - DRY RUN: только запись в `trades.json`
   - Сохраняем `entry_price_usd` и `highest_price_usd = entry`

7. **Уведомление** (Telegram-рассылка всем подписчикам)
   - ⚡ **СИГНАЛ** — реальная сделка
   - ⊙ **AI ВИДИТ ПОТЕНЦИАЛ** — AI сказал BUY, но фильтры строже отсекли

### Стратегия выхода (Risk Management)

| Условие | Действие |
|---------|----------|
| Цена ≥ entry × 2.0 (первый раз) | **Частичный TP**: продаём 50%, остаток продолжает работать |
| Цена ≥ entry × `take_profit_multiplier` | **Полный TP**: закрываем позицию |
| Цена > entry × 1.5 и просадка от пика ≥ 25% | **Trailing stop**: закрываем (фиксируем прибыль) |
| (entry - price) / entry × 100 ≥ `stop_loss_percent` | **Stop loss**: закрываем (минимизация потерь) |

### Защитные лимиты

- `max_concurrent_positions`: не больше N открытых позиций одновременно
- `daily_loss_limit_usd`: стоп торгов после потери $X в день
- `cooldown_seconds`: пауза между входами в позицию
- `total_budget_usd`: общий бюджет (нельзя превысить сумму открытых позиций)

---

## 🎯 Текущая стратегия — Fresh Launch Sniper

> Цель: ловить токены в первые 45 минут жизни, до основного pump-and-dump.

### Параметры обнаружения (`config.yaml` → `dexscreener`)

| Параметр | Значение | Смысл |
|----------|----------|-------|
| `max_token_age_hours` | 0.75 (45 мин) | Только свежак |
| `min_liquidity_usd` | 5000 | Можно выйти без проскальзывания |
| `min_volume_24h_usd` | 8000 | Должна быть активность |
| `min_buy_sell_ratio` | 1.2 | Больше покупок чем продаж |
| `min_holders` | 30 | Не одинокий токен |

### Антифильтры (захардкожены в `dexscreener.py`)

- ❌ `sellers_24h == 0 && buyers_24h > 5` → ХАНИПОТ (никто не может продать)
- ❌ `price_change_24h > 5000%` → поздний вход, дамп близко

### Пороги Claude (`config.yaml` → `analyzer`)

| Параметр | Значение |
|----------|----------|
| `min_score_to_buy` | 0.72 |
| `min_confidence` | 0.65 |
| `max_scam_probability` | 0.45 |
| `block_extreme_risk` | true |

### Параметры торговли (`config.yaml` → `trading`)

| Параметр | Значение |
|----------|----------|
| `max_position_usd` | 5.0 |
| `total_budget_usd` | 20.0 |
| `take_profit_multiplier` | 2.5 (TP при +150%) |
| `stop_loss_percent` | 35.0 |
| `max_concurrent_positions` | 3 |
| `cooldown_seconds` | 180 (3 мин между сделками) |
| `slippage_bps` | 800 (8% — на свежих токенах) |

### Математика

- TP +150%, SL -35% → break-even win-rate ≈ **19%**
- Безопасный win-rate: **30%+**
- При комплексной фильтрации (score+confidence+scam+risk) ожидаем 35-50% win-rate

---

## 🤖 AI-промпт (sentiment.py)

Системный промпт на русском, инструктирует Claude как Solana memecoin hunter.

**Критерии BUY (score ≥ 0.78):**
- Сильный органический buy pressure (buy/sell ratio > 2.0, но < 5.0)
- Растущий volume velocity (volume_5m ускоряется)
- 50+ уникальных покупателей за 5-15 мин
- Цена растёт умеренно (+50%–500%)
- Liquidity ≥ $5k и продолжает расти
- Отсутствие dev dump / sniper bundles

**Критерии SKIP (мгновенный отказ):**
- buy/sell ratio > 5.0 — ХАНИПОТ
- buy/sell ratio < 0.5 — все дампят
- price_change_24h > 5000% — опоздал
- Liquidity < $3k — выйти не сможешь
- < 20 уникальных покупателей при возрасте > 15 мин — мёртвый
- Имя — копия известного токена (PEPE2 и т.п.)

**Формат ответа:** строго валидный JSON.

---

## 📡 Источники данных

### DexScreener API (основной)

| Endpoint | Назначение |
|----------|-----------|
| `/token-profiles/latest/v1` | Свежие токены с профилем |
| `/token-boosts/latest/v1` | Boosted (продвигаемые) |
| `/tokens/v1/{chain}/{addresses}` | Метрики по списку (батч) |
| `/latest/dex/search?q=` | Поиск пар |

Бесплатно, без авторизации, лимит — мягкий.

### Pump.fun (отключён)

Прямой API `frontend-api-v3.pump.fun` блокируется Cloudflare для серверных запросов (возвращает 200 с пустым телом). Чтобы включить, нужен residential-прокси или браузер-эмулятор.

### Telegram Scraper (опционально)

Через `telethon` (user API). Для активации нужны `api_id` и `api_hash` с https://my.telegram.org. Парсит указанные каналы на упоминания токенов.

### Reddit (отключён по умолчанию)

Для активации нужны `client_id` и `client_secret` приложения Reddit.

---

## 🔧 Конфигурация

### config.yaml

Полный пример с комментариями. Ключи можно переопределять переменными окружения (env vars имеют приоритет).

### Переменные окружения

| Env Var | Поле в YAML |
|---------|-------------|
| `SOLANA_PRIVATE_KEY` | `solana.private_key` |
| `SOLANA_RPC_URL` | `solana.rpc_url` |
| `ANTHROPIC_API_KEY` | `analyzer.anthropic_api_key` |
| `ANTHROPIC_BASE_URL` | `analyzer.base_url` (для прокси) |
| `TELEGRAM_API_ID` | `telegram.api_id` |
| `TELEGRAM_API_HASH` | `telegram.api_hash` |
| `REDDIT_CLIENT_ID` | `reddit.client_id` |
| `REDDIT_CLIENT_SECRET` | `reddit.client_secret` |
| `TELEGRAM_BOT_TOKEN` | `notifier.bot_token` |
| `TELEGRAM_CHAT_ID` | `notifier.chat_id` |

### Текущая конфигурация (production)

- AI: внешний прокси Anthropic API (URL и ключ — в `config.yaml`, не в репо)
- Telegram-бот: токен и chat_id'ы — в `config.yaml`, не в репо
- Solana: **DRY RUN** (нет приватного ключа)
- Sources: только DEX Screener (Pump.fun отключён)

---

## 🛰️ Telegram-уведомления

### Подписка

Любой пользователь пишет `/start` боту — добавляется в `data/subscribers.json` и получает все сигналы. `/stop` — отписка.

### Типы сообщений

| Эмодзи | Тип | Когда |
|--------|-----|-------|
| ⚡️ | СИГНАЛ | Реальная покупка (или DRY RUN при прохождении всех фильтров) |
| ⊙ | AI ВИДИТ ПОТЕНЦИАЛ | AI сказал BUY, но наши фильтры строже отсекли (для информации) |
| ＋ | ЧАСТИЧНЫЙ TP | Продали 50% при x2 |
| ▲ | ТЕЙК-ПРОФИТ | Полный выход в плюс |
| ▼ | СТОП-ЛОСС | Выход в минус |
| ⛔ | ОШИБКА БОТА | Только админу (`ADMIN_CHAT_ID = 1717795781`) |

### Стиль

Минималистичный, без цветных эмодзи. Используются Unicode-символы: `▸ ▲ ▼ ┌ │ └ ━ ◉ ＋ － → ⚡️ ⊙ ⛔`

### Защита

- Заблокировавшие бота автоматически удаляются из рассылки (по 403)
- Состояние подписчиков сохраняется в `data/subscribers.json`

---

## 🚀 Запуск и управление

### systemd

Сервис `crypto-bot.service` установлен в `/etc/systemd/system/`. Автозапуск включён.

```bash
# Старт / стоп / рестарт
systemctl start crypto-bot
systemctl stop crypto-bot
systemctl restart crypto-bot

# Статус
systemctl status crypto-bot

# Логи (live)
journalctl -u crypto-bot -f

# Логи за последние N минут
journalctl -u crypto-bot --since "10 min ago"

# Логи только сигналов
journalctl -u crypto-bot --since "1 hour ago" | grep -E "BUY|TP|SL|signal"

# Отключить автозапуск
systemctl disable crypto-bot
```

### Обновление кода

```bash
cd /home/crypto_bot
git pull
# или
git fetch && git checkout <branch>

# Переустановка пакета (если изменились deps)
/home/crypto_bot/venv/bin/pip install -e .

# Рестарт
systemctl restart crypto-bot
```

### Ручной запуск (отладка)

```bash
cd /home/crypto_bot
./venv/bin/python -m src.main
```

---

## 📊 Мониторинг и отладка

### Файлы состояния

- `data/trades.json` — все сделки (статус `open` / `closed_tp` / `closed_sl`)
- `data/subscribers.json` — подписчики Telegram

### Полезные команды

```bash
# Сколько токенов отправлено в нейронку за час
journalctl -u crypto-bot --since "1 hour ago" | grep -c "Analyzing token"

# Распределение действий AI
journalctl -u crypto-bot --since "1 hour ago" \
  | grep -E "action=BUY|action=SKIP|action=WATCH" \
  | awk -F'action=' '{print $2}' | awk '{print $1}' | sort | uniq -c

# Все сигналы за день
journalctl -u crypto-bot --since today | grep -E "BUY SIGNAL|TAKE PROFIT|STOP LOSS"

# Открытые позиции
cat data/trades.json | python3 -m json.tool | grep -A1 '"status": "open"'

# Список подписчиков
cat data/subscribers.json
```

---

## ⚠️ Известные ограничения

1. **Pump.fun отключён** — Cloudflare блокирует серверные запросы. Решение: residential-прокси или Selenium.
2. **DRY RUN** — нет Solana private key. Бот выдаёт сигналы, но реальных сделок нет. Для активации торговли:
   ```bash
   # В config.yaml:
   solana:
     private_key: "<base58-приватный-ключ>"
   # или:
   systemctl edit crypto-bot
   # добавить: Environment=SOLANA_PRIVATE_KEY=...
   systemctl restart crypto-bot
   ```
3. **Бесплатный RPC Solana** — медленный. Для production нужен Helius/QuickNode/Alchemy.
4. **DexScreener rate limits** — мягкие, но при агрессивном сканировании могут включить throttling.
5. **AI-прокси** — внешняя зависимость на `45.130.145.55:20128`. Если прокси упадёт, бот не сможет анализировать.

---

## 🔐 Безопасность

- `private_key` хранится в plain text в `config.yaml`. Для production использовать env var и `EnvironmentFile=` в systemd.
- Telegram bot token также в `config.yaml`.
- Файл `data/trades.json` содержит историю сделок, не критично, но не публичен.
- Логи могут содержать chat_id и адреса кошельков.

---

## 🛠️ Стек технологий

| Слой | Библиотека |
|------|-----------|
| HTTP | `httpx` (async) |
| AI | `anthropic` (AsyncAnthropic с custom base_url) |
| Solana | `solders`, `solana`, `base58` |
| Telegram (parser) | `telethon` |
| Telegram (bot) | прямой `httpx` к Bot API |
| Конфиг | `pyyaml` + dataclasses |
| Хранилище | JSON (без БД, для простоты) |
| Async | `asyncio` |
| Управление | `systemd` |
| Python | 3.12 |

---

## 🔄 Workflow обновлений

1. Изменения в коде через GitHub
2. На сервере: `git pull` или `git checkout <branch>`
3. `/home/crypto_bot/venv/bin/pip install -e /home/crypto_bot` (если были изменения в `pyproject.toml`)
4. `systemctl restart crypto-bot`
5. `journalctl -u crypto-bot -f` — проверить что запустилось без ошибок

---

## 📝 История изменений (что было сделано)

### v0.1 — Базовый функционал
- DEX Screener + Telegram + Claude + Jupiter
- Обнаружение трендовых, простой score-based вход

### v0.2 — Pump.fun + Reddit (ветка `add-pumpfun-reddit-scrapers`)
- Добавлены источники Pump.fun и Reddit
- Расширен `_gather_mentions`

### v0.3 — Telegram-сигналы (ветка `telegram-bot-signals`)
- Уведомления через Telegram-бот
- Сигналы покупки/продажи
- Чёткое HTML-форматирование

### v0.4 — Локальные правки (текущая версия)
- ✅ Custom base_url для Anthropic-клиента (поддержка прокси)
- ✅ Рассылка всем подписчикам через `/start`
- ✅ Все сообщения на русском
- ✅ Минималистичный стиль (без цветных эмодзи)
- ✅ Уведомление об ошибках лично админу
- ✅ Стратегия Fresh Launch (45 минут)
- ✅ Жёсткие фильтры обнаружения + антиханипот
- ✅ Расширенный AI-промпт на русском с volume velocity и 5m метриками
- ✅ Trailing stop + частичный TP (50% при x2)
- ✅ Комплексная проверка перед входом (score+confidence+scam+risk)
- ✅ Двухуровневые сигналы: реальный + информационный
- ✅ Pump.fun отключён (Cloudflare)
- ✅ Замена битого `/latest/dex/pairs/{chain}` на актуальные endpoints

---

## 🎓 Куда копать дальше (идеи на будущее)

1. **Rug-check on-chain** — через `solders` проверять mint authority, freeze authority, LP locked/burned
2. **Социальный сигнал X (Twitter)** — через Twitter API или scraping
3. **Backtesting** — собрать исторические данные DexScreener и проверить стратегию на прошлом
4. **Jito bundles** — для опережения других ботов при покупке
5. **Database** — мигрировать с JSON на SQLite/PostgreSQL для аналитики
6. **Web UI** — простой dashboard на FastAPI для мониторинга
7. **Adaptive thresholds** — динамически менять `min_score_to_buy` на основе win-rate последних N сделок
8. **Whale-tracking** — следить за топ-кошельками; вход после их покупок

---

## 📞 Точки соприкосновения

- **GitHub**: https://github.com/vasya6653666/bot_crypto_sentiment
- **Server**: `/home/crypto_bot`
- **Service**: `crypto-bot.service`
- **Telegram-bot**: настроен через `config.yaml` (`notifier.bot_token`)
- **Admin chat**: задан в `telegram_bot.py` как `ADMIN_CHAT_ID` (для уведомлений об ошибках)
- **AI-прокси**: настроен через `config.yaml` (`analyzer.base_url`)
