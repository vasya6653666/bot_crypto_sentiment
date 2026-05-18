# Crypto Sentiment Bot

AI-бот для автоматической торговли мемкоинами на Solana. Использует Claude API для анализа сентимента, DEX Screener для обнаружения токенов и Jupiter для исполнения сделок.

## Как это работает

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐     ┌──────────┐
│ DEX Screener │────▶│   Telegram   │────▶│  Claude AI  │────▶│ Jupiter  │
│  (новые      │     │  (сентимент  │     │  (анализ +  │     │  (свопы  │
│   токены)    │     │   из чатов)  │     │  скам-чек)  │     │  на DEX) │
└─────────────┘     └──────────────┘     └─────────────┘     └──────────┘
```

1. **Обнаружение**: Бот сканирует DEX Screener на новые и трендовые токены на Solana
2. **Сбор данных**: Парсит Telegram-каналы на упоминания найденных токенов
3. **AI-анализ**: Claude оценивает каждый токен по шкале 0-1 (скам, риски, потенциал)
4. **Торговля**: Если score ≥ 0.7 — автоматическая покупка через Jupiter (лучшие цены на Solana)
5. **Риск-менеджмент**: Автоматический take-profit (x2) и stop-loss (-30%)

## Установка

```bash
# Клонировать репо
git clone https://github.com/<your-username>/crypto-sentiment-bot.git
cd crypto-sentiment-bot

# Создать виртуальное окружение
python3 -m venv venv
source venv/bin/activate

# Установить зависимости
pip install -e .

# Скопировать конфиг
cp config.yaml.example config.yaml
```

## Настройка

### Обязательно:
1. **Anthropic API key** — для AI-анализа
   ```bash
   export ANTHROPIC_API_KEY="sk-ant-..."
   ```

### Для реальной торговли:
2. **Solana кошелёк** — приватный ключ (base58)
   ```bash
   export SOLANA_PRIVATE_KEY="ваш_приватный_ключ"
   ```

3. **RPC URL** (рекомендуется Helius/Alchemy для скорости)
   ```bash
   export SOLANA_RPC_URL="https://mainnet.helius-rpc.com/?api-key=..."
   ```

### Для Telegram-скрапинга (опционально):
4. **Telegram API** — получить на https://my.telegram.org
   ```bash
   export TELEGRAM_API_ID="12345678"
   export TELEGRAM_API_HASH="abcdef1234567890"
   ```

Все ключи можно указать либо в `config.yaml`, либо как переменные окружения (env vars имеют приоритет).

## Запуск

```bash
# Запуск бота
python -m src.main

# Или через entry point
sentiment-bot
```

### Режим DRY RUN

Если не указать `SOLANA_PRIVATE_KEY`, бот будет работать в режиме dry run:
- Сканирует токены
- Анализирует сентимент
- Логирует сигналы BUY/SKIP
- **НЕ** совершает реальных сделок

Это удобно для тестирования и настройки стратегии.

## Конфигурация

Все параметры в `config.yaml`:

| Параметр | По умолчанию | Описание |
|----------|-------------|----------|
| `trading.max_position_usd` | 5.0 | Макс. $ на одну сделку |
| `trading.total_budget_usd` | 20.0 | Общий бюджет |
| `trading.take_profit_multiplier` | 2.0 | TP при x2 |
| `trading.stop_loss_percent` | 30.0 | SL при -30% |
| `trading.max_concurrent_positions` | 4 | Макс. одновременных позиций |
| `trading.cooldown_seconds` | 300 | Пауза между сделками |
| `dexscreener.min_liquidity_usd` | 5000 | Мин. ликвидность |
| `dexscreener.min_volume_24h_usd` | 10000 | Мин. объём за 24ч |
| `dexscreener.max_token_age_hours` | 48 | Макс. возраст токена |
| `analyzer.min_score_to_buy` | 0.7 | Мин. AI-скор для покупки |

## Структура проекта

```
crypto-sentiment-bot/
├── config.yaml.example      # Шаблон конфигурации
├── pyproject.toml            # Зависимости и metadata
├── README.md
└── src/
    ├── main.py               # Главный оркестратор
    ├── config.py              # Загрузка конфигурации
    ├── scrapers/
    │   ├── dexscreener.py     # DEX Screener API
    │   └── telegram_scraper.py # Парсинг Telegram-каналов
    ├── analyzer/
    │   └── sentiment.py       # Claude AI анализатор
    ├── trader/
    │   └── jupiter.py         # Jupiter DEX свопы (Solana)
    └── utils/
        ├── logger.py          # Логирование
        └── db.py              # Хранение сделок (JSON)
```

## Безопасность

- **НИКОГДА** не коммитьте приватные ключи в git
- Используйте переменные окружения для секретов
- Начинайте с маленьких сумм ($3-5 на сделку)
- Всегда тестируйте в DRY RUN режиме сначала

## Disclaimer

Этот бот предназначен для образовательных целей. Торговля криптовалютой сопряжена с высоким риском потери средств. Автор не несёт ответственности за финансовые потери.
