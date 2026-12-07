"""Strategy interface for equity_lf.

A strategy is called once per trading day, *at the close*, with a context
that exposes only point-in-time history. It returns target portfolio
weights; the engine turns them into orders filled at the next open.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date

from .data import Bar, HistoricalDailyData


@dataclass(frozen=True)
class StrategyContext:
    """Read-only, point-in-time view handed to the strategy each day."""

    day: date
    data: HistoricalDailyData
    equity: float
    positions: dict[str, float]  # symbol -> shares currently held

    def history(self, symbol: str, n: int | None = None) -> list[Bar]:
        return self.data.history(symbol, n)

    def latest(self, symbol: str) -> Bar | None:
        return self.data.latest(symbol)

    def symbols(self) -> list[str]:
        return self.data.symbols()


class EquityStrategy(ABC):
    """Subclass and implement `target_weights`.

    Rules (enforced by the engine where possible):
    - Use only `ctx` for market data. Anything else is a look-ahead hazard.
    - Returned weights are fractions of total equity; omitted symbols -> 0.
    - Weights decided at close of day t are executed at the open of t+1.
    """

    @abstractmethod
    def target_weights(self, ctx: StrategyContext) -> dict[str, float]:
        raise NotImplementedError
