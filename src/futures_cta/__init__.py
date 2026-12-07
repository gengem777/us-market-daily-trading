"""futures_cta — event-driven backtest framework for futures CTA strategies.

Completely independent from equity_lf. Core contract:

- Instruments are futures continuous series with an explicit point value.
- Positions are signed contract counts (long/short symmetric).
- Strategy sees only point-in-time history (no look-ahead by construction).
- Target positions decided at close of day t are traded at the OPEN of t+1.
- PnL is mark-to-market daily: (price change) x (point value) x (contracts).
"""

from .data import FuturesBar, Instrument, ContinuousFuturesData
from .strategy import CTAStrategy, CTAContext
from .engine import CTABacktestEngine, CTABacktestResult
from .metrics import summarize_nav_curve
from .engine import CTABacktestEngine, CTABacktestResult, CTACostModel, CTATrade
from .factors import (
    annualized_log_carry,
    cross_sectional_tail_signals,
    ewma_annualized_volatility,
    multi_horizon_trend,
)
from .metrics import summarize_nav_curve
from .strategies import MultiHorizonTSMOMStrategy, TSMOMConfig, TSMOMSignalRecord

__all__ = [
    "FuturesBar",
    "Instrument",
    "ContinuousFuturesData",
    "CTAStrategy",
    "CTAContext",
    "CTABacktestEngine",
    "CTABacktestResult",
    "CTACostModel",
    "CTATrade",
    "multi_horizon_trend",
    "ewma_annualized_volatility",
    "annualized_log_carry",
    "cross_sectional_tail_signals",
    "MultiHorizonTSMOMStrategy",
    "TSMOMConfig",
    "TSMOMSignalRecord",
    "summarize_nav_curve",
]
