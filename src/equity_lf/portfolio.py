"""Cash + share-position accounting for equity_lf."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .data import HistoricalDailyData
from .events import FillEvent


@dataclass
class EquityPortfolio:
    cash: float
    positions: dict[str, float] = field(default_factory=dict)  # symbol -> shares
    fills: list[FillEvent] = field(default_factory=list)

    def apply_fill(self, fill: FillEvent) -> None:
        self.cash -= fill.shares_delta * fill.fill_price
        self.cash -= fill.commission
        new_shares = self.positions.get(fill.symbol, 0.0) + fill.shares_delta
        if abs(new_shares) < 1e-9:
            self.positions.pop(fill.symbol, None)
        else:
            self.positions[fill.symbol] = new_shares
        self.fills.append(fill)

    def market_value(self, data: HistoricalDailyData, day: date) -> float:
        """Mark positions at the given day's close (last released close)."""
        value = self.cash
        for symbol, shares in self.positions.items():
            bar = data.latest(symbol)
            if bar is None:
                raise ValueError(f"no released bar to mark {symbol} on {day}")
            value += shares * bar.close
        return value
