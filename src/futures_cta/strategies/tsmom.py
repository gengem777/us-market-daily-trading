"""Multi-horizon time-series momentum (Grace baseline 1).

Spec (#us-daily-market-desk, Grace 2026-12-07):
- Direction = equal-weight average of sign(return) over 3/6/12 months
  (63/126/252 trading days); no single "best" horizon is picked.
- Each instrument sized to an independent annualised risk unit
  (default 10%) using an EWMA of daily close-to-close returns with
  centre of mass ~60 days.
- Portfolio-level scaling is applied by the PM (``portfolio_scale``).
- Positions are left alone while within ``rebalance_buffer`` of target:
  re-sizing daily on vol-estimate noise costs more than it earns.

Everything is computed from ``ctx.history`` at the close of day t, so the
engine trades it at t+1's open.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..strategy import CTAContext, CTAStrategy

TRADING_DAYS_PER_YEAR = 252


@dataclass(frozen=True)
class TSMOMParams:
    lookbacks: tuple[int, ...] = (63, 126, 252)
    vol_com: float = 60.0                # EWMA centre of mass, in days
    vol_min_obs: int = 60
    instrument_vol_target: float = 0.10  # annualised, per instrument
    portfolio_scale: float = 1.0         # PM overlay, e.g. 1/sqrt(N)
    rebalance_buffer: float = 0.10       # keep current size while within ±10% of target
    round_contracts: bool = False


def ewma_vol(returns: list[float], com: float) -> float:
    """Annualised EWMA vol; alpha = 1 / (1 + com)."""
    if not returns:
        return 0.0
    alpha = 1.0 / (1.0 + com)
    var = returns[0] ** 2
    for r in returns[1:]:
        var = (1 - alpha) * var + alpha * r * r
    return math.sqrt(var * TRADING_DAYS_PER_YEAR)


def tsmom_signal(closes: list[float], lookbacks: tuple[int, ...]) -> float | None:
    """Average of sign(close_t / close_{t-L} - 1) over lookbacks; None if too short."""
    if len(closes) <= max(lookbacks):
        return None
    last = closes[-1]
    signs = []
    for lb in lookbacks:
        past = closes[-1 - lb]
        signs.append(1.0 if last > past else -1.0 if last < past else 0.0)
    return sum(signs) / len(signs)


class MultiHorizonTSMOM(CTAStrategy):
    def __init__(self, params: TSMOMParams = TSMOMParams(), symbols: list[str] | None = None):
        self.params = params
        self.symbols = symbols

    def target_positions(self, ctx: CTAContext) -> dict[str, float]:
        p = self.params
        need = max(max(p.lookbacks), p.vol_min_obs) + 1
        out: dict[str, float] = {}
        for sym in self.symbols or ctx.symbols():
            bars = ctx.history(sym, need)
            if len(bars) < need:
                continue
            closes = [b.close for b in bars]
            if any(c <= 0 for c in closes):
                continue  # percent returns undefined; needs ratio-adjusted series
            signal = tsmom_signal(closes, p.lookbacks)
            if not signal:
                continue
            rets = [closes[i] / closes[i - 1] - 1.0 for i in range(1, len(closes))]
            vol = ewma_vol(rets, p.vol_com)
            if vol <= 0:
                continue
            notional = signal * p.instrument_vol_target / vol * ctx.nav * p.portfolio_scale
            contracts = notional / (closes[-1] * ctx.instrument(sym).point_value)
            held = ctx.positions.get(sym, 0.0)
            if held * contracts > 0 and abs(contracts - held) <= p.rebalance_buffer * abs(contracts):
                contracts = held
            if p.round_contracts:
                contracts = float(round(contracts))
            if contracts:
                out[sym] = contracts
        return out
