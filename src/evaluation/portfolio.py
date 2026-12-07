"""Portfolio layer: combine sleeve return series with lagged risk budgeting.

Every scaling decision for day t uses only returns up to day t-1, so the
combination step cannot add look-ahead on top of the sleeves.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

from .metrics import Series, TRADING_DAYS_PER_YEAR


@dataclass(frozen=True)
class RiskBudgetConfig:
    target_vol: float = 0.10            # annualised portfolio vol target
    ewma_halflife: int = 60             # days, for sleeve and portfolio vol
    min_history: int = 60               # days before a sleeve gets weight
    max_gross_leverage: float = 3.0     # cap on summed |scale| across sleeves
    dd_brake_start: float = -0.10       # start de-risking past this drawdown
    dd_brake_floor: float = 0.5         # minimum exposure multiplier at/after dd_brake_full
    dd_brake_full: float = -0.20


class _Ewma:
    def __init__(self, halflife: int):
        self.lam = 0.5 ** (1.0 / halflife)
        self.var: float | None = None
        self.n = 0

    def update(self, r: float) -> None:
        self.var = r * r if self.var is None else self.lam * self.var + (1 - self.lam) * r * r
        self.n += 1

    def vol(self) -> float:
        return math.sqrt(self.var) * math.sqrt(TRADING_DAYS_PER_YEAR) if self.var else 0.0


def _dd_multiplier(dd: float, cfg: RiskBudgetConfig) -> float:
    if dd >= cfg.dd_brake_start:
        return 1.0
    if dd <= cfg.dd_brake_full:
        return cfg.dd_brake_floor
    frac = (dd - cfg.dd_brake_start) / (cfg.dd_brake_full - cfg.dd_brake_start)
    return 1.0 - frac * (1.0 - cfg.dd_brake_floor)


def combine_sleeves(
    sleeves: dict[str, Series],
    budgets: dict[str, float] | None = None,
    cfg: RiskBudgetConfig = RiskBudgetConfig(),
) -> tuple[Series, list[tuple[date, dict[str, float]]]]:
    """Risk-budgeted combination of sleeve daily returns.

    Each sleeve is scaled to (budget share x target_vol) using its own lagged
    EWMA vol; then the whole book is rescaled toward target_vol with the lagged
    portfolio EWMA vol (ignoring correlation estimates keeps it low-parameter),
    capped by gross leverage, and cut by a drawdown brake on lagged NAV.

    Returns (portfolio daily returns, per-day sleeve scales).
    """
    names = sorted(sleeves)
    budgets = budgets or {n: 1.0 for n in names}
    total_b = sum(budgets[n] for n in names)
    share = {n: budgets[n] / total_b for n in names}

    by_day: dict[date, dict[str, float]] = {}
    for n in names:
        for d, r in sleeves[n]:
            by_day.setdefault(d, {})[n] = r

    sleeve_vol = {n: _Ewma(cfg.ewma_halflife) for n in names}
    port_vol = _Ewma(cfg.ewma_halflife)
    nav, peak = 1.0, 1.0
    out: Series = []
    scales_log: list[tuple[date, dict[str, float]]] = []

    for d in sorted(by_day):
        rets = by_day[d]
        # Scales from information available at the prior close.
        base: dict[str, float] = {}
        for n in names:
            ev = sleeve_vol[n]
            if ev.n >= cfg.min_history and ev.vol() > 0:
                base[n] = share[n] * cfg.target_vol / ev.vol()
        scales = dict(base)
        if port_vol.n >= cfg.min_history and port_vol.vol() > 0 and scales:
            # port_vol tracks the *unlevered* combination, so this ratio corrects
            # for diversification without fitting a covariance matrix.
            k = cfg.target_vol / port_vol.vol()
            scales = {n: s * k for n, s in scales.items()}
        gross = sum(abs(s) for s in scales.values())
        if gross > cfg.max_gross_leverage:
            scales = {n: s * cfg.max_gross_leverage / gross for n, s in scales.items()}
        mult = _dd_multiplier(nav / peak - 1.0, cfg)
        scales = {n: s * mult for n, s in scales.items()}

        r_port = sum(scales.get(n, 0.0) * rets.get(n, 0.0) for n in names)
        out.append((d, r_port))
        scales_log.append((d, scales))

        # Update state with today's realised returns (used from tomorrow on).
        for n in names:
            if n in rets:
                sleeve_vol[n].update(rets[n])
        if base:
            port_vol.update(sum(base[n] * rets.get(n, 0.0) for n in base))
        nav *= 1.0 + r_port
        peak = max(peak, nav)

    return out, scales_log
