"""Performance statistics on daily return series (pure Python, no deps).

Every function takes either a NAV curve ``[(date, nav), ...]`` (as produced by
``equity_lf`` / ``futures_cta``) or a daily return series ``[(date, r), ...]``,
so the same numbers are computed for both strategy families.
"""

from __future__ import annotations

import math
from datetime import date

TRADING_DAYS_PER_YEAR = 252

Series = list[tuple[date, float]]


def returns_from_nav(curve: Series) -> Series:
    """Simple daily returns; the first NAV point only seeds the series."""
    out: Series = []
    for (_, prev), (day, cur) in zip(curve, curve[1:]):
        if prev <= 0:
            raise ValueError(f"non-positive NAV before {day}: {prev}")
        out.append((day, cur / prev - 1.0))
    return out


def nav_from_returns(returns: Series, start_nav: float = 1.0) -> list[float]:
    navs = [start_nav]
    for _, r in returns:
        navs.append(navs[-1] * (1.0 + r))
    return navs


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _std(xs: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    m = _mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def skewness(xs: list[float]) -> float:
    n = len(xs)
    s = _std(xs)
    if n < 3 or s == 0:
        return 0.0
    m = _mean(xs)
    return sum(((x - m) / s) ** 3 for x in xs) / n


def kurtosis(xs: list[float]) -> float:
    """Non-excess kurtosis (normal = 3), as used by the PSR/DSR formulas."""
    n = len(xs)
    s = _std(xs)
    if n < 4 or s == 0:
        return 3.0
    m = _mean(xs)
    return sum(((x - m) / s) ** 4 for x in xs) / n


def sharpe(xs: list[float], periods_per_year: int = TRADING_DAYS_PER_YEAR) -> float:
    s = _std(xs)
    return _mean(xs) / s * math.sqrt(periods_per_year) if s > 0 else 0.0


def drawdown_stats(navs: list[float]) -> tuple[float, int]:
    """(max drawdown as a negative fraction, longest underwater spell in periods)."""
    peak = navs[0] if navs else 0.0
    max_dd, spell, longest = 0.0, 0, 0
    for v in navs:
        if v >= peak:
            peak, spell = v, 0
        else:
            spell += 1
            longest = max(longest, spell)
            max_dd = min(max_dd, v / peak - 1.0)
    return max_dd, longest


def perf_stats(returns: Series, periods_per_year: int = TRADING_DAYS_PER_YEAR) -> dict[str, float]:
    xs = [r for _, r in returns]
    n = len(xs)
    if n == 0:
        return {"n_days": 0.0}
    navs = nav_from_returns(returns)
    years = n / periods_per_year
    cagr = navs[-1] ** (1.0 / years) - 1.0 if navs[-1] > 0 else -1.0
    ann_vol = _std(xs) * math.sqrt(periods_per_year)
    downside = [min(x, 0.0) for x in xs]
    dd_dev = math.sqrt(sum(d * d for d in downside) / n) * math.sqrt(periods_per_year)
    max_dd, longest_uw = drawdown_stats(navs)
    return {
        "n_days": float(n),
        "cagr": cagr,
        "ann_vol": ann_vol,
        "sharpe": sharpe(xs, periods_per_year),
        "sortino": (_mean(xs) * periods_per_year / dd_dev) if dd_dev > 0 else 0.0,
        "max_drawdown": max_dd,
        "longest_underwater_days": float(longest_uw),
        "calmar": (cagr / -max_dd) if max_dd < 0 else 0.0,
        "skew": skewness(xs),
        "kurtosis": kurtosis(xs),
        "hit_rate": sum(1 for x in xs if x > 0) / n,
    }
