"""Generate MVP signal stubs for `run daily` merge."""

from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from us_desk.signals import engines

_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_CFG = _REPO_ROOT / "config" / "signals_v1.yaml"


def load_signal_config(path: Path | None = None) -> dict[str, Any]:
    cfg_path = path or _DEFAULT_CFG
    with cfg_path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_closes_from_cache(
    cache_dir: Path,
    tickers: list[str],
    *,
    as_of: date | None = None,
) -> dict[str, list[float]]:
    """Read `data/cache/bars/daily/{ticker}.csv` with columns date,close or adj_close."""
    out: dict[str, list[float]] = {}
    for ticker in tickers:
        path = cache_dir / f"{ticker}.csv"
        if not path.is_file():
            continue
        closes: list[float] = []
        with path.open(encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if as_of is not None and row.get("date") and row["date"] > as_of.isoformat():
                    break
                price = row.get("adj_close") or row.get("close")
                if price in (None, ""):
                    continue
                closes.append(float(price))
        if closes:
            out[ticker] = closes
    return out


def generate_all(
    bars_by_ticker: dict[str, list[float]],
    equity_tickers: list[str],
    *,
    cfg: dict[str, Any] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    cfg = cfg or load_signal_config()
    equity_bars = {t: bars_by_ticker[t] for t in equity_tickers if t in bars_by_ticker}

    mom_cfg = cfg.get("mom_20d_breakout") or {}
    rev_cfg = cfg.get("mean_rev_5d") or {}
    cta_cfg = cfg.get("cta_etf_trend_50") or {}
    etfs = list(cfg.get("cta_etfs") or ["SPY"])

    cta_bars = {t: bars_by_ticker[t] for t in etfs if t in bars_by_ticker}
    # Allow ETFs that also appear in equity list
    for t in etfs:
        if t in bars_by_ticker:
            cta_bars[t] = bars_by_ticker[t]

    return {
        "mom_20d_breakout": engines.mom_20d_breakout(equity_bars, **_filter_kwargs(mom_cfg)),
        "mean_rev_5d": engines.mean_rev_5d(equity_bars, **_filter_kwargs(rev_cfg)),
        "cta_etf_trend_50": engines.cta_etf_trend_50(
            cta_bars,
            etfs,
            **_filter_kwargs(cta_cfg),
        ),
    }


def _filter_kwargs(section: dict[str, Any]) -> dict[str, Any]:
    allowed = {
        "lookback_n",
        "top_pct",
        "horizon_days",
        "rev_n",
        "sma_n",
        "bottom_pct",
    }
    return {k: v for k, v in section.items() if k in allowed}


def write_stubs(
    repo_root: Path,
    as_of: date,
    by_signal: dict[str, list[dict[str, Any]]],
    *,
    stubs_dir: str | None = None,
) -> list[Path]:
    cfg = load_signal_config()
    rel = stubs_dir or cfg.get("stubs_dir") or "data/signals/stubs"
    root = repo_root / rel
    written: list[Path] = []
    for signal_id, rows in by_signal.items():
        out = root / signal_id / f"{as_of.isoformat()}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "as_of_date": as_of.isoformat(),
            "signal_id": signal_id,
            "signals": rows,
        }
        out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        written.append(out)
    return written


def generate_and_write_stubs(
    repo_root: Path,
    as_of: date,
    equity_tickers: list[str],
    *,
    cache_dir: Path | None = None,
    bars_by_ticker: dict[str, list[float]] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    cfg = load_signal_config()
    etfs = list(cfg.get("cta_etfs") or [])
    tickers = list(dict.fromkeys([*equity_tickers, *etfs]))
    if bars_by_ticker is None:
        cache = cache_dir or (repo_root / "data" / "cache" / "bars" / "daily")
        bars_by_ticker = load_closes_from_cache(cache, tickers, as_of=as_of)
    by_signal = generate_all(bars_by_ticker, equity_tickers, cfg=cfg)
    write_stubs(repo_root, as_of, by_signal)
    return by_signal
