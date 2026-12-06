from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from us_desk.config import load_yaml
from us_desk.paths import repo_path


def resolve_top100(as_of: date) -> list[str]:
    cfg: dict[str, Any] = load_yaml("mvp_v1.yaml")
    top_n = int(cfg.get("top_n", 100))
    universe_dir = repo_path("data", "universe")
    cached = universe_dir / f"top100_{as_of.isoformat()}.csv"
    if cached.is_file():
        return _read_ticker_column(cached)[:top_n]
    sp_files = sorted(universe_dir.glob("sp500_asof_*.csv"), reverse=True)
    if sp_files:
        tickers = _read_ticker_column(sp_files[0])
        tickers = tickers[:top_n]
    else:
        tickers = list(cfg.get("bootstrap_tickers", ["SPY"]))
    out_dir = repo_path("data", "cache", "universe")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"top100_{as_of.isoformat()}.csv"
    if not out_path.is_file():
        out_path.write_text("ticker\n" + "\n".join(tickers) + "\n", encoding="utf-8")
    return tickers


def _read_ticker_column(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").strip().splitlines()
    if not lines:
        return []
    header = [h.strip().lower() for h in lines[0].split(",")]
    if "ticker" in header:
        idx = header.index("ticker")
        return [row.split(",")[idx].strip() for row in lines[1:] if row.strip()]
    return [row.strip() for row in lines if row.strip()]