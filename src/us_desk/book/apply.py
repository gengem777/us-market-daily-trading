from __future__ import annotations

from datetime import date
from typing import Any


BOOK_VERSION = "us_daily_book_mvp_v1"
DEFAULT_EQUITY_BUDGET = 0.70
DEFAULT_CTA_BUDGET = 0.20
SINGLE_NAME_CAP = 0.10
MAX_NEW_EQUITY_NAMES = 3


def apply_book(
    as_of: date,
    signals: list[dict[str, Any]],
    prior: dict[str, Any],
    *,
    brief: dict[str, Any] | None = None,
    equity_budget: float = DEFAULT_EQUITY_BUDGET,
    cta_budget: float = DEFAULT_CTA_BUDGET,
    top100: set[str] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]], str]:
    """Build target paper book from signal bundle + optional brief risk gate.

    Returns (positions_doc, trade_rows, eod_line).
    """
    nav = float(prior.get("nav_usd") or 100_000)
    macro = _macro_bias(brief)
    eq_budget = equity_budget * (0.5 if macro == "risk-off" else 1.0)

    equity_longs = _collapse_equity(signals, top100=top100)
    cta_targets = _collapse_cta(signals)

    prior_weights = {
        p["ticker"]: float(p.get("weight") or 0.0)
        for p in prior.get("positions") or []
        if p.get("ticker")
    }
    prior_equity = {
        p["ticker"]
        for p in prior.get("positions") or []
        if p.get("sleeve") == "equity" and float(p.get("weight") or 0) > 0
    }

    # Turnover soft-cap: prefer existing equity names, then at most N new.
    ranked = sorted(equity_longs.items(), key=lambda kv: (-kv[1]["score"], kv[0]))
    kept: list[tuple[str, dict[str, Any]]] = []
    new_count = 0
    for ticker, info in ranked:
        if ticker in prior_equity:
            kept.append((ticker, info))
            continue
        if macro == "risk-off":
            continue
        if new_count >= MAX_NEW_EQUITY_NAMES:
            continue
        kept.append((ticker, info))
        new_count += 1

    equity_positions: list[dict[str, Any]] = []
    if kept and eq_budget > 0:
        raw = eq_budget / len(kept)
        w = min(raw, SINGLE_NAME_CAP)
        # If caps bind, leave residual in cash (do not rescale above cap).
        for ticker, info in kept:
            equity_positions.append(
                {
                    "ticker": ticker,
                    "side": "long",
                    "weight": round(w, 6),
                    "sleeve": "equity",
                    "signal_ids": info["signal_ids"],
                }
            )

    cta_positions: list[dict[str, Any]] = []
    for ticker, info in cta_targets.items():
        if info["side"] != "long" or cta_budget <= 0:
            continue
        cta_positions.append(
            {
                "ticker": ticker,
                "side": "long",
                "weight": round(cta_budget, 6),
                "sleeve": "cta",
                "signal_ids": info["signal_ids"],
            }
        )

    positions = equity_positions + cta_positions
    invested = sum(float(p["weight"]) for p in positions)
    cash = max(0.0, 1.0 - invested) * nav

    book = {
        "as_of_date": as_of.isoformat(),
        "nav_usd": nav,
        "cash_usd": round(cash, 2),
        "positions": positions,
        "meta": {
            "book_version": BOOK_VERSION,
            "logic_changed": False,
            "equity_budget": eq_budget,
            "cta_budget": cta_budget,
            "macro_bias": macro,
            "signal_count": len(signals),
        },
    }

    trades = _diff_trades(prior_weights, positions, as_of)
    eod_line = format_eod_line(book)
    return book, trades, eod_line


def format_eod_line(book: dict[str, Any]) -> str:
    as_of = book.get("as_of_date") or "?"
    nav = float(book.get("nav_usd") or 0) or 1.0
    cash_pct = 100.0 * float(book.get("cash_usd") or 0) / nav
    equity = [p for p in book.get("positions") or [] if p.get("sleeve") == "equity"]
    cta = [p for p in book.get("positions") or [] if p.get("sleeve") == "cta"]
    eq_pct = 100.0 * sum(float(p.get("weight") or 0) for p in equity)
    if cta:
        cta_bits = ", ".join(
            f"{p['ticker']} {p.get('side', '?')} {100*float(p.get('weight') or 0):.0f}%"
            for p in cta
        )
    else:
        cta_bits = "flat"
    meta = book.get("meta") or {}
    logic = "yes" if meta.get("logic_changed") else "no"
    return (
        f"EOD {as_of} | equity {len(equity)} names @ {eq_pct:.0f}% | "
        f"CTA: {cta_bits} | cash {cash_pct:.0f}% | "
        f"signals={meta.get('signal_count', 0)} | logic_changed={logic}"
    )


def _macro_bias(brief: dict[str, Any] | None) -> str:
    if not brief:
        return "neutral"
    bias = str(brief.get("macro_bias") or "neutral").strip().lower()
    if bias in {"risk-off", "risk_off", "riskoff"}:
        return "risk-off"
    if bias in {"risk-on", "risk_on", "riskon"}:
        return "risk-on"
    return "neutral"


def _collapse_equity(
    signals: list[dict[str, Any]],
    *,
    top100: set[str] | None,
) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for row in signals:
        if _asset_class(row) != "equity":
            continue
        if str(row.get("side") or "").lower() != "long":
            continue
        ticker = str(row.get("ticker") or "").upper().strip()
        if not ticker:
            continue
        if top100 is not None and ticker not in top100:
            continue
        score = float(row.get("score") or 0.0)
        sid = str(row.get("signal_id") or "unknown")
        prev = out.get(ticker)
        if prev is None or score > prev["score"]:
            out[ticker] = {"score": score, "signal_ids": [sid]}
        elif sid not in prev["signal_ids"]:
            prev["signal_ids"].append(sid)
    return out


def _collapse_cta(signals: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for row in signals:
        if _asset_class(row) != "cta":
            continue
        ticker = str(row.get("ticker") or "").upper().strip()
        if not ticker:
            continue
        side = str(row.get("side") or "flat").lower()
        sid = str(row.get("signal_id") or "unknown")
        score = float(row.get("score") or 0.0)
        prev = out.get(ticker)
        if prev is None or score >= prev["score"]:
            out[ticker] = {"side": side, "score": score, "signal_ids": [sid]}
    return out


def _asset_class(row: dict[str, Any]) -> str:
    raw = str(row.get("asset_class") or "equity").lower().strip()
    if raw in {"cta", "trend", "managed_futures"}:
        return "cta"
    return "equity"


def _diff_trades(
    prior_weights: dict[str, float],
    positions: list[dict[str, Any]],
    as_of: date,
) -> list[dict[str, Any]]:
    target = {p["ticker"]: float(p["weight"]) for p in positions}
    sleeves = {p["ticker"]: p.get("sleeve") for p in positions}
    tickers = sorted(set(prior_weights) | set(target))
    rows: list[dict[str, Any]] = []
    for ticker in tickers:
        frm = float(prior_weights.get(ticker) or 0.0)
        to = float(target.get(ticker) or 0.0)
        if abs(frm - to) < 1e-9:
            action = "hold"
        elif frm <= 0 and to > 0:
            action = "enter"
        elif frm > 0 and to <= 0:
            action = "exit"
        elif to > frm:
            action = "add"
        else:
            action = "trim"
        rows.append(
            {
                "as_of_date": as_of.isoformat(),
                "ticker": ticker,
                "action": action,
                "from_weight": round(frm, 6),
                "to_weight": round(to, 6),
                "sleeve": sleeves.get(ticker)
                or ("cta" if ticker in {"SPY", "DBC", "QQQ"} else "equity"),
            }
        )
    return rows
