"""Register the pre-specified price factors E001 through E015.

The formulas live in ``equity_lf.factors`` and ``momentum_12_1``. Filing
factors and the market-model factors are not registered: the context does
not yet carry prior-session membership, split-adjusted shares, or filings.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

from ..data import Bar
from ..factors import (
    amihud,
    cheap,
    clv,
    hl_range,
    intraday,
    ltrev_5y,
    max_21,
    near_high,
    overnight,
    rev_21,
    season_5y,
    skew_252,
    vol_shock,
    zero_vol,
)
from ..strategies.mom_12_1 import momentum_12_1
from ..strategy import StrategyContext
from .library import CrossSectionalFactor, FactorLibrary


def _closes(bars: Sequence[Bar]) -> list[float]:
    return [bar.close for bar in bars]


def _mom(bars: Sequence[Bar]) -> float | None:
    return momentum_12_1(_closes(bars))


def _rev(bars: Sequence[Bar]) -> float | None:
    return rev_21(_closes(bars))


def _ltrev(bars: Sequence[Bar]) -> float | None:
    return ltrev_5y(_closes(bars))


def _near_high(bars: Sequence[Bar]) -> float | None:
    return near_high(_closes(bars))


def _max_21(bars: Sequence[Bar]) -> float | None:
    return max_21(_closes(bars))


def _skew(bars: Sequence[Bar]) -> float | None:
    return skew_252(_closes(bars))


def _overnight(bars: Sequence[Bar]) -> float | None:
    return overnight([bar.open for bar in bars], _closes(bars))


def _intraday(bars: Sequence[Bar]) -> float | None:
    return intraday([bar.open for bar in bars], _closes(bars))


def _range(bars: Sequence[Bar]) -> float | None:
    return hl_range([bar.high for bar in bars], [bar.low for bar in bars], _closes(bars))


def _clv(bars: Sequence[Bar]) -> float | None:
    return clv([bar.high for bar in bars], [bar.low for bar in bars], _closes(bars))


def _zero_vol(bars: Sequence[Bar]) -> float | None:
    return zero_vol([bar.volume for bar in bars])


def _amihud(bars: Sequence[Bar]) -> float | None:
    return amihud(_closes(bars), [bar.volume for bar in bars])


def _vol_shock(bars: Sequence[Bar]) -> float | None:
    return vol_shock([bar.volume for bar in bars])


def _cheap(bars: Sequence[Bar]) -> float | None:
    return cheap(_closes(bars))


def _season(bars: Sequence[Bar]) -> float | None:
    return season_5y([bar.day for bar in bars], _closes(bars))


class PriceFactor(CrossSectionalFactor):
    """One price factor. Names with no finite value are omitted."""

    def __init__(
        self,
        name: str,
        compute: Callable[[Sequence[Bar]], float | None],
        sessions: int | None,
    ):
        self._name = name
        self._compute = compute
        self._sessions = sessions

    @property
    def name(self) -> str:
        return self._name

    def exposures(self, ctx: StrategyContext) -> dict[str, float]:
        values: dict[str, float] = {}
        for symbol in ctx.symbols():
            bars = ctx.history(symbol, self._sessions)
            if self._sessions is not None and len(bars) < self._sessions:
                continue
            value = self._compute(bars)
            if value is None:
                continue
            if not math.isfinite(value):
                raise ValueError(f"{self._name} produced a non-finite exposure for {symbol}")
            values[symbol] = value
        return values


# Registration order is the keep-order. A lower id stays when two factors
# fail the 0.70 rule. Sessions is the number of released bars the formula needs.
PRICE_FACTORS: tuple[tuple[str, Callable[[Sequence[Bar]], float | None], int | None], ...] = (
    ("E001", _mom, 253),
    ("E002", _rev, 22),
    ("E003", _ltrev, 1261),
    ("E004", _near_high, 252),
    ("E005", _max_21, 22),
    ("E006", _skew, 253),
    ("E007", _overnight, 22),
    ("E008", _intraday, 21),
    ("E009", _range, 21),
    ("E010", _clv, 21),
    ("E011", _zero_vol, 21),
    ("E012", _amihud, 22),
    ("E013", _vol_shock, 21),
    ("E014", _cheap, 1),
    ("E015", _season, None),
)


def register_price_factors(library: FactorLibrary | None = None) -> FactorLibrary:
    """Register E001 through E015. Later ids are not registered in this round."""

    library = library or FactorLibrary()
    for name, compute, sessions in PRICE_FACTORS:
        library.register(PriceFactor(name, compute, sessions))
    return library
