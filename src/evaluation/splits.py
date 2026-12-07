"""Sample splitting: research (in-sample) vs held-out, yearly and walk-forward windows."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .metrics import Series, perf_stats

DEFAULT_SPLIT = date(2019, 1, 1)  # research <= 2018-12-31; held-out from 2019


def split_returns(returns: Series, split_date: date = DEFAULT_SPLIT) -> tuple[Series, Series]:
    ins = [(d, r) for d, r in returns if d < split_date]
    oos = [(d, r) for d, r in returns if d >= split_date]
    return ins, oos


def yearly_stats(returns: Series) -> dict[int, dict[str, float]]:
    by_year: dict[int, Series] = {}
    for d, r in returns:
        by_year.setdefault(d.year, []).append((d, r))
    return {y: perf_stats(rs) for y, rs in sorted(by_year.items())}


@dataclass(frozen=True)
class WalkForwardWindow:
    train_start: date
    train_end: date   # inclusive
    test_start: date
    test_end: date    # inclusive


def walk_forward_windows(
    first_year: int, last_year: int, train_years: int = 5, expanding: bool = False
) -> list[WalkForwardWindow]:
    """Yearly walk-forward windows inside the research period.

    Each window trains on ``train_years`` years (or everything since
    ``first_year`` if ``expanding``) and tests on the following calendar year.
    Researchers fit on train, freeze, then score on test; the held-out period
    is never part of any window.
    """
    out = []
    for test_year in range(first_year + train_years, last_year + 1):
        start_year = first_year if expanding else test_year - train_years
        out.append(
            WalkForwardWindow(
                train_start=date(start_year, 1, 1),
                train_end=date(test_year - 1, 12, 31),
                test_start=date(test_year, 1, 1),
                test_end=date(test_year, 12, 31),
            )
        )
    return out
