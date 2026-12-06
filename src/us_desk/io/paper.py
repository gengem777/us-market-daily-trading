from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from us_desk.book import apply_book


def load_positions(path: Path) -> dict[str, Any]:
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {
        "as_of_date": None,
        "nav_usd": 100_000,
        "cash_usd": 100_000,
        "positions": [],
        "meta": {"book_version": "us_daily_book_mvp_v1"},
    }


def update_paper_from_signals(
    positions_path: Path,
    trades_path: Path,
    as_of: date,
    signals: list[dict[str, Any]],
    *,
    brief: dict[str, Any] | None = None,
    top100: set[str] | None = None,
    equity_budget: float = 0.70,
    cta_budget: float = 0.20,
) -> tuple[dict[str, Any], str]:
    prior = load_positions(positions_path)
    book, trades, eod_line = apply_book(
        as_of,
        signals,
        prior,
        brief=brief,
        equity_budget=equity_budget,
        cta_budget=cta_budget,
        top100=top100,
    )
    positions_path.parent.mkdir(parents=True, exist_ok=True)
    positions_path.write_text(json.dumps(book, indent=2) + "\n", encoding="utf-8")
    trades_path.parent.mkdir(parents=True, exist_ok=True)
    with trades_path.open("a", encoding="utf-8") as f:
        for row in trades:
            f.write(json.dumps(row) + "\n")
    return book, eod_line


def touch_paper_after_signals(
    positions_path: Path,
    trades_path: Path,
    as_of: date,
    signal_count: int,
) -> dict[str, Any]:
    book, _ = update_paper_from_signals(positions_path, trades_path, as_of, [])
    book.setdefault("meta", {})["last_signal_count"] = signal_count
    positions_path.write_text(json.dumps(book, indent=2) + "\n", encoding="utf-8")
    return book
