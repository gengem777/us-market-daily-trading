"""Research-period-only parameter sweeps.

``run_grid`` never sees held-out data: the caller's ``run`` function receives
the research cutoff and must build its engine from bars before that date.
Every grid point is a registered trial for the Deflated Sharpe count.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass
from datetime import date
from typing import Callable

from .metrics import Series, perf_stats, returns_from_nav
from .splits import DEFAULT_SPLIT


@dataclass
class GridResult:
    axes: dict[str, list]
    sharpe_by_index: dict[tuple, float]
    best_index: tuple

    @property
    def n_trials(self) -> int:
        return len(self.sharpe_by_index)

    def params_at(self, index: tuple) -> dict:
        return {k: self.axes[k][i] for k, i in zip(self.axes, index)}

    @property
    def best_params(self) -> dict:
        return self.params_at(self.best_index)


def run_grid(
    axes: dict[str, list],
    run: Callable[[dict, date], Series],
    research_end: date = DEFAULT_SPLIT,
) -> GridResult:
    """Sweep the Cartesian grid; ``run(params, cutoff)`` returns a NAV curve.

    Curves are clipped at ``research_end`` again here so a careless ``run``
    still cannot score on held-out days.
    """
    names = list(axes)
    scores: dict[tuple, float] = {}
    for index in itertools.product(*(range(len(axes[n])) for n in names)):
        params = {n: axes[n][i] for n, i in zip(names, index)}
        curve = [(d, v) for d, v in run(params, research_end) if d < research_end]
        scores[index] = perf_stats(returns_from_nav(curve)).get("sharpe", 0.0) if len(curve) > 2 else 0.0
    return GridResult(axes=axes, sharpe_by_index=scores, best_index=plateau_argmax(scores))


def plateau_argmax(scores: dict[tuple, float], max_step: int = 1) -> tuple:
    """Pick the point whose neighbourhood (itself + neighbours) scores best on average.

    Choosing the centre of a good region instead of the single highest point
    is the desk's guard against selecting an isolated spike.
    """
    def smoothed(k: tuple) -> float:
        vals = [v for j, v in scores.items() if all(abs(a - b) <= max_step for a, b in zip(j, k))]
        return sum(vals) / len(vals)

    return max(scores, key=smoothed)
