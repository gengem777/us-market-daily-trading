"""Multiple-testing and robustness checks.

- Probabilistic / Deflated Sharpe Ratio: Bailey & Lopez de Prado (2012, 2014).
- Parameter plateau: is the chosen point surrounded by similarly good
  neighbours, or is it an isolated spike?
- Cross-asset consistency: does the same frozen rule work across groups?

All Sharpe ratios passed to the PSR/DSR functions are *per period*
(not annualised); helpers convert where noted.
"""

from __future__ import annotations

import math
from statistics import NormalDist

_N = NormalDist()
EULER_GAMMA = 0.5772156649015329


def probabilistic_sharpe_ratio(
    sr: float, n_obs: int, skew: float = 0.0, kurt: float = 3.0, sr_benchmark: float = 0.0
) -> float:
    """P(true SR > sr_benchmark) given an observed per-period SR over n_obs returns."""
    if n_obs < 2:
        return 0.0
    denom = 1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr * sr
    if denom <= 0:
        return 0.0
    return _N.cdf((sr - sr_benchmark) * math.sqrt(n_obs - 1) / math.sqrt(denom))


def expected_max_sharpe(n_trials: int, var_trial_sr: float) -> float:
    """Expected max per-period SR among n_trials skill-less strategies."""
    if n_trials <= 1 or var_trial_sr <= 0:
        return 0.0
    a = _N.inv_cdf(1.0 - 1.0 / n_trials)
    b = _N.inv_cdf(1.0 - 1.0 / (n_trials * math.e))
    return math.sqrt(var_trial_sr) * ((1.0 - EULER_GAMMA) * a + EULER_GAMMA * b)


def deflated_sharpe_ratio(
    sr: float,
    n_obs: int,
    n_trials: int,
    var_trial_sr: float,
    skew: float = 0.0,
    kurt: float = 3.0,
) -> float:
    """PSR against the SR a lucky search over n_trials variants would produce."""
    return probabilistic_sharpe_ratio(sr, n_obs, skew, kurt, expected_max_sharpe(n_trials, var_trial_sr))


def annual_to_period_sr(sr_annual: float, periods_per_year: int = 252) -> float:
    return sr_annual / math.sqrt(periods_per_year)


def parameter_plateau(
    grid: dict[tuple, float], chosen: tuple, max_step: int = 1
) -> dict[str, float]:
    """Compare the chosen grid point with its neighbours.

    ``grid`` maps a tuple of parameter *indices* (position in each parameter's
    candidate list) to a score such as Sharpe. Neighbours are points whose
    indices all differ from ``chosen`` by at most ``max_step``.
    ``plateau_ratio`` near 1 means a flat plateau; well below 1 means a spike.
    """
    if chosen not in grid:
        raise KeyError(f"chosen point {chosen} not in grid")
    best = grid[chosen]
    neigh = [
        v
        for k, v in grid.items()
        if k != chosen and len(k) == len(chosen) and all(abs(a - b) <= max_step for a, b in zip(k, chosen))
    ]
    if not neigh:
        return {"chosen": best, "neighbour_mean": float("nan"), "neighbour_min": float("nan"),
                "plateau_ratio": float("nan"), "n_neighbours": 0.0}
    mean_n = sum(neigh) / len(neigh)
    return {
        "chosen": best,
        "neighbour_mean": mean_n,
        "neighbour_min": min(neigh),
        "plateau_ratio": (mean_n / best) if best > 0 else float("nan"),
        "n_neighbours": float(len(neigh)),
    }


def cross_asset_consistency(sharpe_by_group: dict[str, float]) -> dict[str, float]:
    """Sign agreement and dispersion of one frozen rule across asset groups."""
    vals = list(sharpe_by_group.values())
    if not vals:
        return {"n_groups": 0.0}
    n = len(vals)
    mean_v = sum(vals) / n
    std_v = math.sqrt(sum((v - mean_v) ** 2 for v in vals) / (n - 1)) if n > 1 else 0.0
    return {
        "n_groups": float(n),
        "positive_share": sum(1 for v in vals if v > 0) / n,
        "mean_sharpe": mean_v,
        "min_sharpe": min(vals),
        "dispersion": std_v,
    }
