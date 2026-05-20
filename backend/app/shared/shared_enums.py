"""
Перечисления, общие для нескольких доменов.

Доменные enum'ы (которые используются только внутри одного модуля) живут
в `<domain>_models.py` соответствующего домена.
"""

from __future__ import annotations

import enum


class TradeStatus(str, enum.Enum):
    OPEN = "open"
    CLOSED_TP = "closed_tp"
    CLOSED_SL = "closed_sl"
    CLOSED_TRAILING = "closed_trailing"
    CLOSED_MANUAL = "closed_manual"
    FAILED = "failed"


class TradeEventType(str, enum.Enum):
    ENTRY = "entry"
    PARTIAL_TP = "partial_tp"
    TAKE_PROFIT = "take_profit"
    STOP_LOSS = "stop_loss"
    TRAILING_STOP = "trailing_stop"
    MANUAL_CLOSE = "manual_close"
    PRICE_UPDATE = "price_update"


class SignalAction(str, enum.Enum):
    BUY = "BUY"
    WATCH = "WATCH"
    SKIP = "SKIP"


class RiskLevel(str, enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    EXTREME = "EXTREME"


class BotDecision(str, enum.Enum):
    BUY_EXECUTED = "BUY_EXECUTED"
    SKIP_BY_FILTER = "SKIP_BY_FILTER"
    SKIP_BY_BUDGET = "SKIP_BY_BUDGET"
    SKIP_BY_COOLDOWN = "SKIP_BY_COOLDOWN"
    SKIP_BY_AI = "SKIP_BY_AI"


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    OPERATOR = "operator"
    READONLY = "readonly"


class SourceName(str, enum.Enum):
    DEXSCREENER = "dexscreener"
    PUMPFUN = "pumpfun"
    TELEGRAM_PARSER = "telegram_parser"
    REDDIT = "reddit"
    AI_PROXY = "ai_proxy"
    SOLANA_RPC = "solana_rpc"


class ConfigCategory(str, enum.Enum):
    STRATEGY = "strategy"
    AI = "ai"
    SOURCES = "sources"
    NOTIFIER = "notifier"
    SOLANA = "solana"
    SYSTEM = "system"


class ConfigValueType(str, enum.Enum):
    STRING = "string"
    NUMBER = "number"
    BOOLEAN = "boolean"
    JSON = "json"
    SECRET = "secret"


class BroadcastStatus(str, enum.Enum):
    QUEUED = "queued"
    SENDING = "sending"
    DONE = "done"
    PARTIAL_FAILURE = "partial_failure"
    FAILED = "failed"


class ServiceAction(str, enum.Enum):
    START = "start"
    STOP = "stop"
    RESTART = "restart"
    GIT_PULL = "git_pull"
    RELOAD_CONFIG = "reload_config"


class ServiceActionResult(str, enum.Enum):
    SUCCESS = "success"
    FAILURE = "failure"
    PARTIAL = "partial"
