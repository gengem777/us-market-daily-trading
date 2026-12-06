"""Pure-Python daily signal engines (no pandas required)."""

from __future__ import annotations

from typing import Any


def _closes(series: list[float]) -> list[float]:
    return [float(x) for x in series]


def _sma(values: list[float], n: int) -> float | None:
    if len(values) < n:
        return None
    window = values[-n:]
    return sum(window) / n


def _dense_rank_desc(scores: list[float]) -> list[int]:
    """Dense rank 1..k with highest score = 1."""
    order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
    ranks = [0] * len(scores)
    rank = 0
    prev: float | None = None
    for i in order:
        if prev is None or scores[i] != prev:
            rank += 1
            prev = scores[i]
        ranks[i] = rank
    return ranks


def mom_20d_breakout(
    bars: dict[str, list[float]],
    *,
    lookback_n: int = 20,
    top_pct: float = 0.20,
    horizon_days: int = 5,
) -> list[dict[str, Any]]:
    """bars: ticker -> chronological closes ending at as_of."""
    candidates: list[tuple[str, float]] = []
    for ticker, raw in bars.items():
        px = _closes(raw)
        if len(px) < lookback_n + 1:
            continue
        window = px[-(lookback_n):]
        last = window[-1]
        ret = last / px[-(lookback_n + 1)] - 1.0
        if last >= max(window):
            candidates.append((ticker, ret))

    if not candidates:
        return []

    candidates.sort(key=lambda x: x[1], reverse=True)
    k = max(1, int(len(candidates) * top_pct + 1e-9))
    # If top_pct of breakouts is small, keep at least 1 when any breakout exists
    chosen = candidates[:k]
    scores = [c[1] for c in chosen]
    ranks = _dense_rank_desc(scores)
    rows: list[dict[str, Any]] = []
    for (ticker, score), rank in zip(chosen, ranks):
        rows.append(
            {
                "signal_id": "mom_20d_breakout",
                "asset_class": "equity",
                "ticker": ticker,
                "side": "long",
                "score": round(score, 6),
                "rank": rank,
                "horizon_days": horizon_days,
                "meta": {"lookback_n": lookback_n, "top_pct": top_pct},
            }
        )
    return rows


def mean_rev_5d(
    bars: dict[str, list[float]],
    *,
    rev_n: int = 5,
    sma_n: int = 20,
    bottom_pct: float = 0.20,
    horizon_days: int = 3,
) -> list[dict[str, Any]]:
    eligible: list[tuple[str, float]] = []
    need = max(rev_n + 1, sma_n)
    for ticker, raw in bars.items():
        px = _closes(raw)
        if len(px) < need:
            continue
        last = px[-1]
        sma = _sma(px, sma_n)
        if sma is None or last < sma:
            continue
        ret = last / px[-(rev_n + 1)] - 1.0
        eligible.append((ticker, ret))

    if not eligible:
        return []

    eligible.sort(key=lambda x: x[1])  # weakest first
    k = max(1, int(len(eligible) * bottom_pct + 1e-9))
    chosen = eligible[:k]
    scores = [-r for _, r in chosen]
    ranks = _dense_rank_desc(scores)
    rows: list[dict[str, Any]] = []
    for (ticker, ret), rank, score in zip(chosen, ranks, scores):
        rows.append(
            {
                "signal_id": "mean_rev_5d",
                "asset_class": "equity",
                "ticker": ticker,
                "side": "long",
                "score": round(score, 6),
                "rank": rank,
                "horizon_days": horizon_days,
                "meta": {
                    "rev_n": rev_n,
                    "sma_n": sma_n,
                    "bottom_pct": bottom_pct,
                    "ret_5": round(ret, 6),
                },
            }
        )
    return rows


def cta_etf_trend_50(
    bars: dict[str, list[float]],
    etfs: list[str],
    *,
    sma_n: int = 50,
    horizon_days: int = 10,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    scored: list[tuple[str, float]] = []
    for ticker in etfs:
        raw = bars.get(ticker)
        if not raw:
            continue
        px = _closes(raw)
        if len(px) < sma_n:
            continue
        last = px[-1]
        sma = _sma(px, sma_n)
        if sma is None or sma <= 0:
            continue
        if last > sma:
            scored.append((ticker, last / sma - 1.0))

    if not scored:
        return []

    scores = [s for _, s in scored]
    ranks = _dense_rank_desc(scores)
    for (ticker, score), rank in zip(scored, ranks):
        rows.append(
            {
                "signal_id": "cta_etf_trend_50",
                "asset_class": "cta",
                "ticker": ticker,
                "side": "long",
                "score": round(score, 6),
                "rank": rank,
                "horizon_days": horizon_days,
                "meta": {"sma_n": sma_n},
            }
        )
    return rows
