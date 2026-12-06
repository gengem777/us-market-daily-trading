from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any


def load_positions(path: Path) -> dict[str, Any]:
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {
        "as_of_date": None,
        "nav_usd": 100_000,
        "cash_usd": 100_000,
        "positions": [],
        "meta": {"book_version": "us_daily_book_v0"},
    }


def touch_paper_after_signals(
    positions_path: Path,
    trades_path: Path,
    as_of: date,
    signal_count: int,
) -> dict[str, Any]:
    book = load_positions(positions_path)
    book["as_of_date"] = as_of.isoformat()
    book.setdefault("meta", {})["last_signal_count"] = signal_count
    book["meta"]["note"] = "MVP stub — Chak #9 wires book rules"
    positions_path.parent.mkdir(parents=True, exist_ok=True)
    positions_path.write_text(json.dumps(book, indent=2) + "\n", encoding="utf-8")
    trades_path.parent.mkdir(parents=True, exist_ok=True)
    line = {
        "as_of_date": as_of.isoformat(),
        "action": "noop_stub",
        "signal_count": signal_count,
    }
    with trades_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(line) + "\n")
    return book