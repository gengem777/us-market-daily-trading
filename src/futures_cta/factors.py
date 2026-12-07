"""Low-complexity futures CTA factors.

The functions in this module are deliberately stateless. Callers must pass
point-in-time observations only; no function reads files or global data.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from datetime import date


def multi_horizon_trend(
    closes: Sequence[float],
    lookbacks: Sequence[int] = (63, 126, 252),
) -> float:
    """Average the signs of trailing returns over fixed lookback horizons.

    The result is in [-1, 1]. A horizon contributes zero until enough history
    exists, so callers can distinguish gradual warm-up from future-data fills.
    """

    if not lookbacks:
        raise ValueError("lookbacks must not be empty")
    if any(lb <= 0 for lb in lookbacks):
        raise ValueError("lookbacks must be positive")
    if any(price <= 0 or not math.isfinite(price) for price in closes):
        raise ValueError("closes must be finite and positive")

    signs: list[float] = []
    for lookback in lookbacks:
        if len(closes) <= lookback:
            signs.append(0.0)
            continue
        trailing_return = closes[-1] / closes[-1 - lookback] - 1.0
        signs.append(1.0 if trailing_return > 0 else -1.0 if trailing_return < 0 else 0.0)
    return sum(signs) / len(signs)


def ewma_annualized_volatility(
    closes: Sequence[float],
    *,
    center_of_mass: float = 60.0,
    annualization: int = 252,
) -> float | None:
    """Estimate annualized volatility with an EWMA of close-to-close returns.

    ``center_of_mass=60`` corresponds to decay ``60 / 61``. The newest return
    receives the largest weight. At least two returns are required.
    """

    if center_of_mass <= 0:
        raise ValueError("center_of_mass must be positive")
    if annualization <= 0:
        raise ValueError("annualization must be positive")
    if any(price <= 0 or not math.isfinite(price) for price in closes):
        raise ValueError("closes must be finite and positive")
    if len(closes) < 3:
        return None

    returns = [new / old - 1.0 for old, new in zip(closes, closes[1:])]
    decay = center_of_mass / (center_of_mass + 1.0)
    weights = [(1.0 - decay) * decay ** i for i in range(len(returns) - 1, -1, -1)]
    weight_sum = sum(weights)
    mean = sum(weight * value for weight, value in zip(weights, returns)) / weight_sum
    variance = (
        sum(weight * (value - mean) ** 2 for weight, value in zip(weights, returns))
        / weight_sum
    )
    return math.sqrt(max(variance, 0.0) * annualization)


def annualized_log_carry(
    near_price: float,
    next_price: float,
    near_expiry: date,
    next_expiry: date,
) -> float:
    """Annualized front-to-next curve slope, positive in backwardation.

    This is a curve signal, not a realized roll return. Prices and expiry
    metadata must be observations available at the signal timestamp.
    """

    if near_price <= 0 or next_price <= 0:
        raise ValueError("futures prices must be positive")
    days = (next_expiry - near_expiry).days
    if days <= 0:
        raise ValueError("next_expiry must be after near_expiry")
    return (math.log(near_price) - math.log(next_price)) * 365.0 / days


def cross_sectional_tail_signals(
    values: Mapping[str, float],
    *,
    tail_fraction: float = 0.3,
) -> dict[str, float]:
    """Return market-neutral {-1, 0, +1} signals from cross-sectional tails."""

    if not 0 < tail_fraction <= 0.5:
        raise ValueError("tail_fraction must be in (0, 0.5]")
    if not values:
        return {}
    if any(not math.isfinite(value) for value in values.values()):
        raise ValueError("factor values must be finite")

    ranked = sorted(values, key=lambda symbol: (values[symbol], symbol))
    tail_size = max(1, int(len(ranked) * tail_fraction))
    if 2 * tail_size > len(ranked):
        tail_size = len(ranked) // 2
    signals = {symbol: 0.0 for symbol in ranked}
    if tail_size == 0:
        return signals
    for symbol in ranked[:tail_size]:
        signals[symbol] = -1.0
    for symbol in ranked[-tail_size:]:
        signals[symbol] = 1.0
    return signals
