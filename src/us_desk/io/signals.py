from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any


def merge_signal_stubs(stubs_dir: Path, as_of: date) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not stubs_dir.is_dir():
        return rows
    suffix = f"{as_of.isoformat()}.json"
    for path in sorted(stubs_dir.rglob(f"*{suffix}")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            rows.extend(payload)
        elif isinstance(payload, dict) and "signals" in payload:
            rows.extend(payload["signals"])
        elif isinstance(payload, dict):
            rows.append(payload)
    return rows


def write_signal_bundle(
    out_path: Path,
    as_of: date,
    signals: list[dict[str, Any]],
    *,
    universe: str,
    bar_source: str,
) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc = {
        "as_of_date": as_of.isoformat(),
        "universe": universe,
        "bar_source": bar_source,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "signals": signals,
    }
    out_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")