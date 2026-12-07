"""Pre-registered equity factor definitions, E002 through E024.

E001 is ``momentum_12_1`` in ``equity_lf.strategies.mom_12_1``. Filing factors
E025 through E100 are specified in ``docs/strategy/equity_factor_library_v0.md``
and are not implemented here. Every function returns None when the input is
too short or not usable. None means missing. Callers must not fill it.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import date


def _prices_ok(values: Sequence[float]) -> bool:
    return all(math.isfinite(value) and value > 0 for value in values)


def _finite(values: Sequence[float]) -> bool:
    return all(math.isfinite(value) for value in values)


def daily_returns(closes: Sequence[float]) -> list[float] | None:
    """Simple close-to-close returns. The last return ends on the last close."""

    if len(closes) < 2 or not _prices_ok(closes):
        return None
    return [new / old - 1.0 for old, new in zip(closes, closes[1:])]


def rev_21(closes: Sequence[float]) -> float | None:
    """E002. Minus the 21-session return ending at t."""

    if len(closes) < 22 or not _prices_ok(closes[-22:]):
        return None
    return -(closes[-1] / closes[-22] - 1.0)


def ltrev_5y(closes: Sequence[float]) -> float | None:
    """E003. Minus the return from t-1260 to t-252."""

    if len(closes) < 1261 or not _prices_ok((closes[-1261], closes[-253])):
        return None
    return -(closes[-253] / closes[-1261] - 1.0)


def near_high(closes: Sequence[float]) -> float | None:
    """E004. Close divided by the highest close in the last 252 sessions."""

    if len(closes) < 252 or not _prices_ok(closes[-252:]):
        return None
    window = closes[-252:]
    return window[-1] / max(window)


def max_21(closes: Sequence[float]) -> float | None:
    """E005. Minus the largest daily return in the last 21 sessions."""

    returns = daily_returns(closes[-22:]) if len(closes) >= 22 else None
    if not returns:
        return None
    return -max(returns)


def skew_252(closes: Sequence[float]) -> float | None:
    """E006. Minus the population skewness of the last 252 daily returns."""

    returns = daily_returns(closes[-253:]) if len(closes) >= 253 else None
    if not returns or len(returns) != 252:
        return None
    mean = sum(returns) / len(returns)
    moments = [value - mean for value in returns]
    variance = sum(value * value for value in moments) / len(returns)
    if variance <= 0:
        return None
    third = sum(value ** 3 for value in moments) / len(returns)
    return -(third / variance ** 1.5)


def overnight(opens: Sequence[float], closes: Sequence[float]) -> float | None:
    """E007. Mean open-to-previous-close return over 21 sessions.

    ``opens`` and ``closes`` are aligned and end on day t. The previous close
    for the first open is ``closes[-22]``.
    """

    if len(opens) < 21 or len(closes) < 22:
        return None
    window_opens = opens[-21:]
    window_closes = closes[-22:-1]
    if not _prices_ok(window_opens) or not _prices_ok(window_closes):
        return None
    jumps = [open_ / close - 1.0 for open_, close in zip(window_opens, window_closes)]
    return sum(jumps) / len(jumps)


def intraday(opens: Sequence[float], closes: Sequence[float]) -> float | None:
    """E008. Minus the mean open-to-close return over 21 sessions."""

    if len(opens) < 21 or len(closes) < 21:
        return None
    window_opens = opens[-21:]
    window_closes = closes[-21:]
    if not _prices_ok(window_opens) or not _prices_ok(window_closes):
        return None
    moves = [close / open_ - 1.0 for open_, close in zip(window_opens, window_closes)]
    return -(sum(moves) / len(moves))


def hl_range(highs: Sequence[float], lows: Sequence[float], closes: Sequence[float]) -> float | None:
    """E009. Minus the mean (high-low)/close over 21 sessions."""

    if min(len(highs), len(lows), len(closes)) < 21:
        return None
    window = list(zip(highs[-21:], lows[-21:], closes[-21:]))
    spans: list[float] = []
    for high, low, close in window:
        if not (math.isfinite(high) and math.isfinite(low) and math.isfinite(close)):
            return None
        if high < low or close <= 0 or low <= 0:
            return None
        spans.append((high - low) / close)
    return -(sum(spans) / len(spans))


def clv(highs: Sequence[float], lows: Sequence[float], closes: Sequence[float]) -> float | None:
    """E010. Mean close location in the day's range. Days with high == low are skipped."""

    if min(len(highs), len(lows), len(closes)) < 21:
        return None
    locations: list[float] = []
    for high, low, close in zip(highs[-21:], lows[-21:], closes[-21:]):
        if not (math.isfinite(high) and math.isfinite(low) and math.isfinite(close)):
            return None
        if high < low or close < low or close > high:
            return None
        if high == low:
            continue
        locations.append((close - low) / (high - low))
    if not locations:
        return None
    return sum(locations) / len(locations)


def zero_vol(volumes: Sequence[float]) -> float | None:
    """E011. Fraction of the last 21 sessions with volume equal to 0."""

    if len(volumes) < 21:
        return None
    window = volumes[-21:]
    if not _finite(window) or any(value < 0 for value in window):
        return None
    return sum(value == 0 for value in window) / 21.0


def amihud(closes: Sequence[float], volumes: Sequence[float]) -> float | None:
    """E012. Mean |return| / dollar volume over the last 21 sessions.

    Sessions with volume 0 are skipped. Absent if none remain.
    """

    if len(closes) < 22 or len(volumes) < 21:
        return None
    returns = daily_returns(closes[-22:])
    window_volumes = volumes[-21:]
    if returns is None or not _finite(window_volumes) or any(value < 0 for value in window_volumes):
        return None
    ratios: list[float] = []
    for ret, close, volume in zip(returns, closes[-21:], window_volumes):
        if volume == 0:
            continue
        ratios.append(abs(ret) / (close * volume))
    if not ratios:
        return None
    return sum(ratios) / len(ratios)


def vol_shock(volumes: Sequence[float]) -> float | None:
    """E013. Minus the last 5 sessions' volume divided by the last 21."""

    if len(volumes) < 21:
        return None
    window = volumes[-21:]
    if not _finite(window) or any(value < 0 for value in window):
        return None
    total = sum(window)
    if total == 0:
        return None
    return -(sum(window[-5:]) / total)


def cheap(closes: Sequence[float]) -> float | None:
    """E014. Minus the log of the latest close."""

    if not closes or not _prices_ok(closes[-1:]):
        return None
    return -math.log(closes[-1])


def season_5y(days: Sequence[date], closes: Sequence[float]) -> float | None:
    """E015. Mean return in the same calendar month over the prior five years.

    A year is dropped when that month contains one of the last 21 sessions.
    The month's return is its last close divided by its first close, minus 1.
    """

    if len(days) != len(closes) or len(days) < 22 or not _prices_ok(closes):
        return None
    if list(days) != sorted(days) or len(set(days)) != len(days):
        return None
    recent = set(days[-21:])
    month = days[-1].month
    by_year: dict[int, list[float]] = {}
    for day, close in zip(days, closes):
        if day.month == month and day.year < days[-1].year:
            by_year.setdefault(day.year, []).append(close)
    samples: list[float] = []
    for year in range(days[-1].year - 5, days[-1].year):
        month_closes = by_year.get(year)
        if not month_closes or len(month_closes) < 2:
            continue
        month_days = [day for day in days if day.year == year and day.month == month]
        if recent.intersection(month_days):
            continue
        samples.append(month_closes[-1] / month_closes[0] - 1.0)
    if not samples:
        return None
    return sum(samples) / len(samples)


def _slope(y: Sequence[float], x: Sequence[float]) -> float | None:
    n = len(y)
    if n < 2 or n != len(x) or not _finite(y) or not _finite(x):
        return None
    mean_x = sum(x) / n
    mean_y = sum(y) / n
    var_x = sum((value - mean_x) ** 2 for value in x)
    if var_x == 0:
        return None
    cov = sum((xx - mean_x) * (yy - mean_y) for xx, yy in zip(x, y))
    return cov / var_x


def beta(stock_returns: Sequence[float], market_returns: Sequence[float]) -> float | None:
    """E016. Minus the 252-day slope on the equal-weight market return."""

    if len(stock_returns) < 252 or len(market_returns) < 252:
        return None
    slope = _slope(stock_returns[-252:], market_returns[-252:])
    if slope is None:
        return None
    return -slope


def down_beta(stock_returns: Sequence[float], market_returns: Sequence[float]) -> float | None:
    """E017. Minus the slope on negative-market days inside the last 252."""

    if len(stock_returns) < 252 or len(market_returns) < 252:
        return None
    paired = [
        (stock, market)
        for stock, market in zip(stock_returns[-252:], market_returns[-252:])
        if market < 0
    ]
    if len(paired) < 30:
        return None
    slope = _slope([stock for stock, _ in paired], [market for _, market in paired])
    if slope is None:
        return None
    return -slope


def _residuals(y: Sequence[float], x: Sequence[float]) -> list[float] | None:
    slope = _slope(y, x)
    if slope is None:
        return None
    n = len(y)
    intercept = sum(y) / n - slope * (sum(x) / n)
    return [yy - intercept - slope * xx for yy, xx in zip(y, x)]


def ivol(stock_returns: Sequence[float], market_returns: Sequence[float]) -> float | None:
    """E018. Minus the residual standard deviation over 21 sessions."""

    if len(stock_returns) < 21 or len(market_returns) < 21:
        return None
    residuals = _residuals(stock_returns[-21:], market_returns[-21:])
    if residuals is None:
        return None
    variance = sum(value * value for value in residuals) / len(residuals)
    return -math.sqrt(variance)


def res_mom(stock_returns: Sequence[float], market_returns: Sequence[float]) -> float | None:
    """E019. Intercept from t-252 through t-21.

    The sum of in-sample residuals is zero whenever the regression has an
    intercept, so the signal is the intercept. ``stock_returns[-1]`` is day t.
    The fit does not see t-20 through t.
    """

    if len(stock_returns) < 253 or len(market_returns) < 253:
        return None
    y = stock_returns[-253:-21]
    x = market_returns[-253:-21]
    slope = _slope(y, x)
    if slope is None or len(y) != 232:
        return None
    return sum(y) / len(y) - slope * (sum(x) / len(x))


def coskew(stock_returns: Sequence[float], market_returns: Sequence[float]) -> float | None:
    """E020. Oriented coskewness over 252 sessions. Higher means more negative raw coskew."""

    if len(stock_returns) < 252 or len(market_returns) < 252:
        return None
    y = stock_returns[-252:]
    x = market_returns[-252:]
    if not _finite(y) or not _finite(x):
        return None
    mean_y = sum(y) / len(y)
    mean_x = sum(x) / len(x)
    ey = [value - mean_y for value in y]
    ex = [value - mean_x for value in x]
    var_y = sum(value * value for value in ey) / len(ey)
    var_x = sum(value * value for value in ex) / len(ex)
    if var_y <= 0 or var_x <= 0:
        return None
    raw = sum(a * b * b for a, b in zip(ey, ex)) / len(ey)
    return -(raw / (math.sqrt(var_y) * var_x))


def _r_squared(y: Sequence[float], columns: Sequence[Sequence[float]]) -> float | None:
    """Population R-squared of y on an intercept plus the given columns."""

    n = len(y)
    if n < 2 or not _finite(y):
        return None
    cols: list[list[float]] = [[1.0] * n]
    for column in columns:
        if len(column) != n or not _finite(column):
            return None
        cols.append(list(column))
    k = len(cols)
    matrix = [[sum(cols[i][t] * cols[j][t] for t in range(n)) for j in range(k)] for i in range(k)]
    rhs = [sum(cols[i][t] * y[t] for t in range(n)) for i in range(k)]
    scale = [max(abs(matrix[i][i]), 1.0) for i in range(k)]
    for i in range(k):
        for j in range(k):
            matrix[i][j] /= scale[i]
        rhs[i] /= scale[i]
    for pivot in range(k):
        choose = max(range(pivot, k), key=lambda row: abs(matrix[row][pivot]))
        if abs(matrix[choose][pivot]) < 1e-12:
            return None
        if choose != pivot:
            matrix[pivot], matrix[choose] = matrix[choose], matrix[pivot]
            rhs[pivot], rhs[choose] = rhs[choose], rhs[pivot]
        divisor = matrix[pivot][pivot]
        for row in range(pivot + 1, k):
            factor = matrix[row][pivot] / divisor
            rhs[row] -= factor * rhs[pivot]
            for col in range(pivot, k):
                matrix[row][col] -= factor * matrix[pivot][col]
    beta = [0.0] * k
    for row in range(k - 1, -1, -1):
        tail = sum(matrix[row][col] * beta[col] for col in range(row + 1, k))
        if abs(matrix[row][row]) < 1e-12:
            return None
        beta[row] = (rhs[row] - tail) / matrix[row][row]
    mean_y = sum(y) / n
    sst = sum((value - mean_y) ** 2 for value in y)
    if sst == 0:
        return None
    fitted = [
        sum(cols[j][t] * beta[j] for j in range(k))
        for t in range(n)
    ]
    sse = sum((actual - fit) ** 2 for actual, fit in zip(y, fitted))
    return 1.0 - sse / sst


def delay(stock_returns: Sequence[float], market_returns: Sequence[float]) -> float | None:
    """E021. Hou-Moskowitz delay over 63 sessions with four market lags.

    ``market_returns`` must extend four sessions before the first stock return
    used. Both series end on day t.
    """

    if len(stock_returns) < 63 or len(market_returns) < 67:
        return None
    y = stock_returns[-63:]
    market = market_returns[-67:]
    lags = [market[4 - lag : len(market) - lag] for lag in range(5)]
    restricted = _r_squared(y, [lags[0]])
    unrestricted = _r_squared(y, lags)
    if restricted is None or unrestricted is None or unrestricted <= 0:
        return None
    return 1.0 - restricted / unrestricted


def industry_peer_mean(peer_values: Sequence[float]) -> float | None:
    """E022. Equal-weight mean of peers. The caller excludes the stock itself."""

    finite = [value for value in peer_values if math.isfinite(value)]
    if len(finite) < 5:
        return None
    return sum(finite) / len(finite)


def turnover(volumes: Sequence[float], shares: Sequence[float]) -> float | None:
    """E023. Minus the mean of volume / shares over 21 sessions."""

    if len(volumes) < 21 or len(shares) < 21:
        return None
    ratios: list[float] = []
    for volume, share in zip(volumes[-21:], shares[-21:]):
        if not (math.isfinite(volume) and math.isfinite(share)) or volume < 0 or share <= 0:
            return None
        ratios.append(volume / share)
    return -(sum(ratios) / len(ratios))


def share_chg(shares: Sequence[float]) -> float | None:
    """E024. Minus the 252-session change in log split-adjusted shares."""

    if len(shares) < 253:
        return None
    latest = shares[-1]
    past = shares[-253]
    if not (math.isfinite(latest) and math.isfinite(past)) or latest <= 0 or past <= 0:
        return None
    return -(math.log(latest) - math.log(past))
