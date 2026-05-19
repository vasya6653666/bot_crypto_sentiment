from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal


@dataclass
class Trade:
    token_address: str
    token_symbol: str
    entry_price_usd: float
    amount_tokens: float
    position_usd: float
    entry_tx: str
    timestamp: str
    status: Literal["open", "closed_tp", "closed_sl", "closed_manual"] = "open"
    exit_price_usd: float = 0.0
    exit_tx: str = ""
    pnl_usd: float = 0.0
    sentiment_score: float = 0.0
    analysis_summary: str = ""
    # Поля для trailing stop и частичного TP
    highest_price_usd: float = 0.0          # Максимальная цена с момента входа
    partial_taken: bool = False              # Снят ли частичный TP (50% при x2)
    amount_remaining: float = 0.0            # Сколько токенов осталось после частичного TP


@dataclass
class Portfolio:
    trades: list[Trade] = field(default_factory=list)
    total_pnl_usd: float = 0.0
    total_invested_usd: float = 0.0

    @property
    def open_trades(self) -> list[Trade]:
        return [t for t in self.trades if t.status == "open"]

    @property
    def open_positions_value(self) -> float:
        return sum(t.position_usd for t in self.open_trades)

    def add_trade(self, trade: Trade) -> None:
        self.trades.append(trade)
        self.total_invested_usd += trade.position_usd

    def close_trade(
        self,
        token_address: str,
        exit_price_usd: float,
        exit_tx: str,
        reason: Literal["closed_tp", "closed_sl", "closed_manual"],
    ) -> Trade | None:
        for trade in self.trades:
            if trade.token_address == token_address and trade.status == "open":
                trade.exit_price_usd = exit_price_usd
                trade.exit_tx = exit_tx
                trade.status = reason
                trade.pnl_usd = (exit_price_usd - trade.entry_price_usd) * trade.amount_tokens
                self.total_pnl_usd += trade.pnl_usd
                return trade
        return None

    def save(self, path: str | Path) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "trades": [asdict(t) for t in self.trades],
            "total_pnl_usd": self.total_pnl_usd,
            "total_invested_usd": self.total_invested_usd,
        }
        p.write_text(json.dumps(data, indent=2))

    @classmethod
    def load(cls, path: str | Path) -> Portfolio:
        p = Path(path)
        if not p.exists():
            return cls()
        data = json.loads(p.read_text())
        trades = [Trade(**t) for t in data.get("trades", [])]
        return cls(
            trades=trades,
            total_pnl_usd=data.get("total_pnl_usd", 0.0),
            total_invested_usd=data.get("total_invested_usd", 0.0),
        )
