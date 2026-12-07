"""Small rank and regression helpers. No third-party math library."""

from __future__ import annotations


def average_ranks(values: list[float]) -> list[float]:
    """1-based ranks. Ties share the average rank."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg = (i + 1 + j + 1) / 2.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def pearson(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    if n != len(ys) or n < 2:
        return None
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = sum((x - mx) ** 2 for x in xs) ** 0.5
    dy = sum((y - my) ** 2 for y in ys) ** 0.5
    if dx == 0.0 or dy == 0.0:
        return None
    return num / (dx * dy)


def spearman(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) != len(ys) or len(xs) < 2:
        return None
    return pearson(average_ranks(xs), average_ranks(ys))


def median(values: list[float]) -> float:
    ordered = sorted(values)
    n = len(ordered)
    if n == 0:
        raise ValueError("median of an empty list")
    mid = n // 2
    if n % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def winsorize_mad(values: dict[str, float], n_mad: float = 5.0) -> dict[str, float]:
    """Clip to median ± n_mad * MAD. A zero MAD leaves the values unchanged."""
    if n_mad <= 0:
        raise ValueError("n_mad must be positive")
    center = median(list(values.values()))
    mad = median([abs(value - center) for value in values.values()])
    if mad == 0.0:
        return dict(values)
    lo = center - n_mad * mad
    hi = center + n_mad * mad
    return {symbol: min(hi, max(lo, value)) for symbol, value in values.items()}


def zscore(values: dict[str, float]) -> dict[str, float]:
    n = len(values)
    if n == 0:
        return {}
    mean = sum(values.values()) / n
    var = sum((value - mean) ** 2 for value in values.values()) / (n - 1) if n > 1 else 0.0
    std = var ** 0.5
    if std == 0.0:
        return {symbol: 0.0 for symbol in values}
    return {symbol: (value - mean) / std for symbol, value in values.items()}


def wls_slope(
    y: list[float], x: list[float], weights: list[float]
) -> tuple[float, float | None] | None:
    """Intercept plus slope, weighted. Returns (slope, t-stat) or None.

    A perfect fit has no residual variance, so the t-stat is None and the
    slope is still returned.
    """
    n = len(y)
    if n < 3 or len(x) != n or len(weights) != n:
        return None
    if any(weight <= 0 for weight in weights):
        return None
    sw = sum(weights)
    swx = sum(w * xi for w, xi in zip(weights, x))
    swy = sum(w * yi for w, yi in zip(weights, y))
    swxx = sum(w * xi * xi for w, xi in zip(weights, x))
    swxy = sum(w * xi * yi for w, xi, yi in zip(weights, x, y))
    det = sw * swxx - swx * swx
    if abs(det) < 1e-12:
        return None
    slope = (sw * swxy - swx * swy) / det
    intercept = (swy - slope * swx) / sw
    sse = sum(
        w * (yi - intercept - slope * xi) ** 2
        for w, xi, yi in zip(weights, x, y)
    )
    sigma2 = sse / (n - 2)
    var_slope = sigma2 * sw / det
    if var_slope <= 0:
        return slope, None
    return slope, slope / (var_slope ** 0.5)


def ols_residuals(y: list[float], controls: list[list[float]]) -> list[float]:
    """Residual of ``y`` on an intercept plus each control column.

    ``controls[i]`` is the control vector for observation ``i``.
    Raises ``ValueError`` when the controls are collinear.
    """
    n = len(y)
    if n == 0 or len(controls) != n:
        raise ValueError("y and controls must have the same non-zero length")
    k = 1 + len(controls[0])
    if any(len(row) != k - 1 for row in controls):
        raise ValueError("control rows must have equal length")
    xtx = [[0.0] * k for _ in range(k)]
    xty = [0.0] * k
    for i in range(n):
        row = [1.0, *controls[i]]
        for a in range(k):
            xty[a] += row[a] * y[i]
            for b in range(k):
                xtx[a][b] += row[a] * row[b]
    beta = _solve(xtx, xty)
    fitted = [
        sum(beta[j] * ([1.0, *controls[i]])[j] for j in range(k)) for i in range(n)
    ]
    return [y[i] - fitted[i] for i in range(n)]


def _solve(matrix: list[list[float]], rhs: list[float]) -> list[float]:
    n = len(rhs)
    aug = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[pivot][col]) < 1e-12:
            raise ValueError("controls are collinear")
        aug[col], aug[pivot] = aug[pivot], aug[col]
        scale = aug[col][col]
        for j in range(col, n + 1):
            aug[col][j] /= scale
        for r in range(n):
            if r == col:
                continue
            factor = aug[r][col]
            for j in range(col, n + 1):
                aug[r][j] -= factor * aug[col][j]
    return [aug[i][n] for i in range(n)]
