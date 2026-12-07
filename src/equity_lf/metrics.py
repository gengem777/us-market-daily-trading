"""Performance metrics for equity_lf backtests (pure Python, no deps)."""

from __future__ import annotations

import math
from datetime import date

TRADING_DAYS_PER_YEAR = 252


def summarize_equity_curve(
    curve: list[tuple[date, float]], periods_per_year: int = TRADING_DAYS_PER_YEAR
) -> dict[str, float]:
    if len(curve) < 2:
        return {"total_return": 0.0, "cagr": 0.0, "sharpe": 0.0, "max_drawdown": 0.0, "n_days": float(len(curve))}

    values = [v for _, v in curve]
    returns = [values[i] / values[i - 1] - 1.0 for i in range(1, len(values))]

    total_return = values[-1] / values[0] - 1.0
    years = len(returns) / periods_per_year
    cagr = (values[-1] / values[0]) ** (1 / years) - 1.0 if years > 0 and values[0] > 0 else 0.0

    mean_r = sum(returns) / len(returns)
    var = sum((r - mean_r) ** 2 for r in returns) / (len(returns) - 1) if len(returns) > 1 else 0.0
    std = math.sqrt(var)
    sharpe = (mean_r / std) * math.sqrt(periods_per_year) if std > 0 else 0.0

    peak = values[0]
    max_dd = 0.0
    for v in values:
        peak = max(peak, v)
        if peak > 0:
            max_dd = min(max_dd, v / peak - 1.0)

    return {
        "total_return": total_return,
        "cagr": cagr,
        "sharpe": sharpe,
        "max_drawdown": max_dd,
        "n_days": float(len(curve)),
    }
