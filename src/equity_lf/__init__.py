"""equity_lf — event-driven backtest framework for low-frequency (daily) equity strategies.

Completely independent from futures_cta. Core contract:

- Strategy sees only point-in-time history (no look-ahead by construction).
- Signals generated at close of day t are filled at the OPEN of day t+1.
- Strategies express intent as target portfolio weights.
"""

from .data import Bar, HistoricalDailyData
from .strategy import EquityStrategy, StrategyContext
from .engine import EquityBacktestEngine, BacktestResult
from .metrics import summarize_equity_curve
from .strategies import CrossSectionalMom12_1, Mom12_1Config, Mom12_1Record
from .strategies.mom_12_1 import momentum_12_1

__all__ = [
    "Bar",
    "HistoricalDailyData",
    "EquityStrategy",
    "StrategyContext",
    "EquityBacktestEngine",
    "BacktestResult",
    "summarize_equity_curve",
    "CrossSectionalMom12_1",
    "Mom12_1Config",
    "Mom12_1Record",
    "momentum_12_1",
]
