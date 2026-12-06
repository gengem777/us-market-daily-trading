from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from typing import Any

from us_desk.config import load_yaml
from us_desk.data.loader import load_universe_config
from us_desk.io.paper import update_paper_from_signals
from us_desk.io.signals import merge_signal_stubs, write_signal_bundle
from us_desk.paths import repo_path
from us_desk.social.x_ingest import run_x_ingest
from us_desk.signals.generate import generate_and_write_stubs
from us_desk.universe.top100 import resolve_top100


@dataclass
class DailyRunResult:
    as_of: date
    tickers: list[str]
    signal_count: int
    bundle_path: str
    positions_path: str
    summary_path: str
    eod_line: str
    social_path: str | None = None


def run_daily(
    as_of: date,
    *,
    skip_fetch: bool = False,
    skip_social: bool = False,
    skip_signals: bool = False,
    notify_feishu: bool | None = None,
) -> DailyRunResult:
    mvp = load_yaml("mvp_v1.yaml")
    data_cfg = load_universe_config()
    bar_source = data_cfg["bar_source_primary"]
    universe_label = mvp.get("universe_mode", "top100")
    equity_budget = float(mvp.get("equity_sleeve_budget", 0.70))
    cta_budget = float(mvp.get("cta_sleeve_budget", 0.20))

    social_path: str | None = None
    if not skip_social:
        social_out = run_x_ingest(as_of)
        social_path = str(social_out.relative_to(repo_path()))

    tickers = resolve_top100(as_of)
    top100 = {t.upper() for t in tickers}
    if not skip_fetch:
        _refresh_bar_cache(tickers, as_of, lookback=int(mvp.get("bar_lookback_days", 60)))

    if not skip_signals:
        cache_dir = repo_path("data", "cache", "bars", "daily")
        generate_and_write_stubs(repo_path(), as_of, tickers, cache_dir=cache_dir)

    stubs_dir = repo_path(mvp["signals_dir"], "stubs")
    signals = merge_signal_stubs(stubs_dir, as_of)

    bundle_path = repo_path(mvp["signals_dir"], f"{as_of.isoformat()}.json")
    write_signal_bundle(
        bundle_path,
        as_of,
        signals,
        universe=universe_label,
        bar_source=bar_source,
    )

    brief = _load_brief(as_of)
    paper_dir = repo_path(mvp["paper_dir"])
    positions_path = paper_dir / "positions.json"
    trades_path = paper_dir / f"trades_{as_of.isoformat()}.jsonl"
    _book, eod_line = update_paper_from_signals(
        positions_path,
        trades_path,
        as_of,
        signals,
        brief=brief,
        top100=top100,
        equity_budget=equity_budget,
        cta_budget=cta_budget,
    )

    summary = {
        "as_of_date": as_of.isoformat(),
        "universe": universe_label,
        "ticker_count": len(tickers),
        "signal_count": len(signals),
        "bundle": str(bundle_path.relative_to(repo_path())),
        "positions": str(positions_path.relative_to(repo_path())),
        "eod_line": eod_line,
        "skip_fetch": skip_fetch,
        "skip_social": skip_social,
        "skip_signals": skip_signals,
        "social": social_path,
    }
    summary_path = repo_path("data", "runs", f"{as_of.isoformat()}_summary.json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    import os

    from us_desk.envfile import load_dotenv

    load_dotenv()
    should_notify = notify_feishu
    if should_notify is None:
        should_notify = bool(os.environ.get("FEISHU_WEBHOOK_URL"))
    if should_notify:
        from us_desk.notify.feishu import send_text

        send_text(eod_line)

    return DailyRunResult(
        as_of=as_of,
        tickers=tickers,
        signal_count=len(signals),
        bundle_path=str(bundle_path),
        positions_path=str(positions_path),
        summary_path=str(summary_path),
        eod_line=eod_line,
        social_path=social_path,
    )


def _load_brief(as_of: date) -> dict[str, Any] | None:
    candidates = [
        repo_path("data", "briefs", f"{as_of.isoformat()}.json"),
        repo_path("docs", "daily", f"{as_of.isoformat()}_brief.json"),
    ]
    for path in candidates:
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    return None


def _refresh_bar_cache(tickers: list[str], as_of: date, *, lookback: int) -> None:
    from datetime import timedelta

    start = as_of - timedelta(days=lookback)
    try:
        from us_desk.data.loader import load_daily_bars
    except ImportError:
        return
    cache_root = repo_path("data", "cache", "bars", "daily")
    cache_root.mkdir(parents=True, exist_ok=True)
    for ticker in tickers:
        try:
            frame = load_daily_bars([ticker], start, as_of)
        except Exception:
            continue
        if frame is None or getattr(frame, "empty", True):
            continue
        out = cache_root / f"{ticker}.csv"
        frame.to_csv(out, index=False)
