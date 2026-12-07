"""Event types for the equity_lf event-driven backtest loop."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class MarketEvent:
    """Bars for trading day `day` have been released."""

    day: date


@dataclass(frozen=True)
class SignalEvent:
    """Strategy decision made at the close of `decision_day`.

    `target_weights` maps symbol -> desired fraction of total equity.
    Symbols omitted are treated as target weight 0 (flat).
    """

    decision_day: date
    target_weights: dict[str, float]


@dataclass(frozen=True)
class OrderEvent:
    """Rebalance order derived from a signal; executes at next session open."""

    decision_day: date
    symbol: str
    target_weight: float


@dataclass(frozen=True)
class FillEvent:
    """Executed trade."""

    day: date
    symbol: str
    shares_delta: float
    fill_price: float
    commission: float
