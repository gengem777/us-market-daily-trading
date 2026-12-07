"""Strategy acceptance and portfolio evaluation, shared by equity_lf and futures_cta results.

Consumes only NAV / daily-return series, so it stays independent of either
backtest engine.
"""

from .metrics import perf_stats, returns_from_nav
from .overfit import (
    cross_asset_consistency,
    deflated_sharpe_ratio,
    expected_max_sharpe,
    parameter_plateau,
    probabilistic_sharpe_ratio,
)
from .portfolio import RiskBudgetConfig, combine_sleeves
from .report import AcceptanceReport, Gates, evaluate
from .splits import DEFAULT_SPLIT, split_returns, walk_forward_windows, yearly_stats
from .tuning import GridResult, plateau_argmax, run_grid

__all__ = [
    "AcceptanceReport",
    "DEFAULT_SPLIT",
    "Gates",
    "GridResult",
    "RiskBudgetConfig",
    "plateau_argmax",
    "run_grid",
    "combine_sleeves",
    "cross_asset_consistency",
    "deflated_sharpe_ratio",
    "evaluate",
    "expected_max_sharpe",
    "parameter_plateau",
    "perf_stats",
    "probabilistic_sharpe_ratio",
    "returns_from_nav",
    "split_returns",
    "walk_forward_windows",
    "yearly_stats",
]
