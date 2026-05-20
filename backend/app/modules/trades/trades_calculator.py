"""
Чистые функции расчёта метрик по сделкам. Без БД и состояния.

Используются и в сервисе списка, и в дашборде, и в детальной модалке.
Тестируются изолированно.
"""

from __future__ import annotations

from decimal import Decimal


def pnl_percent(entry: Decimal, current: Decimal) -> float:
    """Процент P&L относительно цены входа."""
    if not entry or entry == 0:
        return 0.0
    return float(((current - entry) / entry) * 100)


def drawdown_from_peak_percent(highest: Decimal, current: Decimal) -> float:
    """Просадка от исторического максимума цены."""
    if not highest or highest == 0:
        return 0.0
    return float(((highest - current) / highest) * 100)


def total_pnl(realized: Decimal, unrealized: Decimal) -> Decimal:
    return (realized or Decimal(0)) + (unrealized or Decimal(0))
