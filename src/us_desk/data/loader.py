"""Market data loaders — v0 binds to yfinance per desk defaults."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import yaml

_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_CONFIG = _REPO_ROOT / "config" / "data_v0.yaml"


def load_universe_config(path: Path | None = None) -> dict[str, Any]:
    cfg_path = path or _DEFAULT_CONFIG
    with cfg_path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_daily_bars(
    tickers: list[str],
    start: date,
    end: date,
    *,
    source: str | None = None,
) -> "Any":
    """
    Return daily OHLCV in long format (see data_manifest_v0 §3).

    v0: `source` defaults to config `bar_source_primary` (yfinance).
  """
    cfg = load_universe_config()
    vendor = source or cfg["bar_source_primary"]
    if vendor != "yfinance":
        raise NotImplementedError(f"v0 loader implements yfinance only; requested {vendor!r}")

    try:
        import yfinance as yf
    except ImportError as e:
        raise ImportError(
            'Install data extras: pip install -e ".[data]"'
        ) from e

    import pandas as pd

    frames = []
    for ticker in tickers:
        hist = yf.Ticker(ticker).history(
            start=start.isoformat(),
            end=end.isoformat(),
            auto_adjust=True,
        )
        if hist.empty:
            continue
        hist = hist.reset_index()
        hist["ticker"] = ticker
        hist["date"] = pd.to_datetime(hist["Date"]).dt.tz_localize(None).dt.date
        hist = hist.rename(
            columns={
                "Open": "open",
                "High": "high",
                "Low": "low",
                "Close": "close",
                "Volume": "volume",
            }
        )
        hist["adj_close"] = hist["close"]
        hist["source"] = "yfinance"
        frames.append(
            hist[
                [
                    "ticker",
                    "date",
                    "open",
                    "high",
                    "low",
                    "close",
                    "volume",
                    "adj_close",
                    "source",
                ]
            ]
        )

    if not frames:
        return pd.DataFrame()

    out = pd.concat(frames, ignore_index=True)
    out["asof_ts"] = pd.Timestamp.utcnow().isoformat()
    return out


def load_universe(as_of: date) -> "Any":
    """Load SP500 membership CSV when present under data/universe/ (see manifest)."""
    import pandas as pd

    universe_dir = _REPO_ROOT / "data" / "universe"
    if not universe_dir.is_dir():
        raise FileNotFoundError(
            f"No universe files under {universe_dir}; add sp500_asof_*.csv per manifest"
        )
    candidates = sorted(universe_dir.glob("sp500_asof_*.csv"), reverse=True)
    if not candidates:
        raise FileNotFoundError("No sp500_asof_*.csv in data/universe/")
    return pd.read_csv(candidates[0])