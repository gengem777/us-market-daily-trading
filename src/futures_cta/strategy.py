"""Strategy interface for futures_cta.

A CTA strategy is called once per trading day, at the close, and returns
target positions in *contracts* (signed: positive long, negative short).
The engine trades to those targets at the next session's open.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date

from .data import ContinuousFuturesData, FuturesBar, Instrument


@dataclass(frozen=True)
class CTAContext:
    """Read-only, point-in-time view handed to the strategy each day."""

    day: date
    data: ContinuousFuturesData
    nav: float
    positions: dict[str, float]  # symbol -> signed contracts currently held

    def history(self, symbol: str, n: int | None = None) -> list[FuturesBar]:
        return self.data.history(symbol, n)

    def latest(self, symbol: str) -> FuturesBar | None:
        return self.data.latest(symbol)

    def instrument(self, symbol: str) -> Instrument:
        return self.data.instrument(symbol)

    def symbols(self) -> list[str]:
        return self.data.symbols()


class CTAStrategy(ABC):
    """Subclass and implement `target_positions`.

    Rules:
    - Use only `ctx` for market data; anything else is a look-ahead hazard.
    - Return {symbol: signed contracts}; omitted symbols -> flat (0).
    - Positions decided at close of day t are traded at the open of t+1.
    - Size positions yourself (e.g. volatility targeting on ctx.nav).
    """

    @abstractmethod
    def target_positions(self, ctx: CTAContext) -> dict[str, float]:
        raise NotImplementedError
