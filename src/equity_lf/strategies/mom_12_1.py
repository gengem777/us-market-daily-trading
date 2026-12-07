"""Pre-registered cross-sectional 12-1 momentum baseline.

Jegadeesh & Titman (1993): trailing 12-month return, skipping the most
recent month. Long-only top quintile, equal weight, reformed on the first
session of each calendar month. Parameters are frozen; do not refit them
on the 2019+ holdout.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from ..strategy import EquityStrategy, StrategyContext


@dataclass(frozen=True)
class Mom12_1Config:
    """Fixed baseline parameters; do not optimize them on the holdout."""

    lookback: int = 252
    skip: int = 21
    top_fraction: float = 0.2
    min_names: int = 5
    min_price: float = 5.0

    def __post_init__(self) -> None:
        if self.lookback <= self.skip:
            raise ValueError("lookback must be longer than skip")
        if self.skip < 0:
            raise ValueError("skip must be non-negative")
        if not 0 < self.top_fraction <= 1:
            raise ValueError("top_fraction must be in (0, 1]")
        if self.min_names < 1:
            raise ValueError("min_names must be positive")
        if self.min_price < 0:
            raise ValueError("min_price must be non-negative")


@dataclass(frozen=True)
class Mom12_1Record:
    signal_asof_date: date
    symbol: str
    score: float
    target_weight: float


def momentum_12_1(closes: list[float], lookback: int = 252, skip: int = 21) -> float | None:
    """Return P[t-skip] / P[t-lookback] - 1. `closes` ends at day t.

    Needs lookback+1 closes. Uses only entries already in the list.
    """
    need = lookback + 1
    if len(closes) < need:
        return None
    recent = closes[-(skip + 1)]
    past = closes[-(lookback + 1)]
    if past <= 0 or recent <= 0:
        return None
    return recent / past - 1.0


class CrossSectionalMom12_1(EquityStrategy):
    """Long the top slice of 12-1 momentum. Cash otherwise.

    Between formation dates the strategy returns the weights implied by
    shares already held, marked at today's close, so the engine does not
    rotate names. A name that stops trading drops out; its weight becomes cash.
    """

    def __init__(self, config: Mom12_1Config | None = None):
        self.config = config or Mom12_1Config()
        self.records: list[Mom12_1Record] = []
        self._formed_month: tuple[int, int] | None = None

    def target_weights(self, ctx: StrategyContext) -> dict[str, float]:
        month = (ctx.day.year, ctx.day.month)
        if self._formed_month == month:
            return self._held_weights(ctx)

        selected = self._select(ctx)
        if selected is None:
            # Not enough history yet: try again tomorrow. If a book already
            # exists, keep it for the rest of this month instead of churning.
            if ctx.positions:
                self._formed_month = month
                return self._held_weights(ctx)
            return {}
        self._formed_month = month

        scores, names = selected
        weight = 1.0 / len(names)
        targets = {symbol: weight for symbol in names}
        for symbol in names:
            self.records.append(
                Mom12_1Record(ctx.day, symbol, scores[symbol], weight)
            )
        return targets

    def _select(
        self, ctx: StrategyContext
    ) -> tuple[dict[str, float], list[str]] | None:
        cfg = self.config
        scores: dict[str, float] = {}
        need = cfg.lookback + 1
        for symbol in ctx.symbols():
            history = ctx.history(symbol, need)
            if len(history) < need:
                continue
            if history[-1].day > ctx.day:
                raise RuntimeError(f"look-ahead bar for {symbol} on {ctx.day}")
            if history[-1].close < cfg.min_price:
                continue
            score = momentum_12_1(
                [bar.close for bar in history], cfg.lookback, cfg.skip
            )
            if score is None:
                continue
            scores[symbol] = score
        if len(scores) < cfg.min_names:
            return None
        k = int(len(scores) * cfg.top_fraction)
        if k < 1:
            return None
        ranked = sorted(scores, key=lambda symbol: (-scores[symbol], symbol))
        return scores, ranked[:k]

    def _held_weights(self, ctx: StrategyContext) -> dict[str, float]:
        if ctx.equity <= 0:
            return {}
        weights: dict[str, float] = {}
        for symbol, shares in ctx.positions.items():
            if shares == 0:
                continue
            bar = ctx.latest(symbol)
            if bar is None:
                continue
            weights[symbol] = shares * bar.close / ctx.equity
        return weights
