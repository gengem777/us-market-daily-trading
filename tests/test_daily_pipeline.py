import json
from datetime import date
from pathlib import Path

from us_desk.io.signals import merge_signal_stubs, write_signal_bundle
from us_desk.pipeline.daily import run_daily
from us_desk.paths import repo_path


def test_run_daily_offline_creates_bundle_and_paper(tmp_path, monkeypatch):
    monkeypatch.chdir(repo_path())
    as_of = date(2025, 12, 5)
    stubs = repo_path("data", "signals", "stubs", "test_sig")
    stubs.mkdir(parents=True, exist_ok=True)
    stub_file = stubs / f"{as_of.isoformat()}.json"
    stub_file.write_text(
        json.dumps([{"signal_id": "test_sig", "ticker": "SPY", "side": "flat", "score": 0}]),
        encoding="utf-8",
    )
    result = run_daily(
        as_of,
        skip_fetch=True,
        skip_social=True,
        skip_signals=True,
        notify_feishu=False,
    )
    assert result.signal_count == 1
    bundle = json.loads(Path(result.bundle_path).read_text(encoding="utf-8"))
    assert bundle["as_of_date"] == "2025-12-05"
    assert len(bundle["signals"]) == 1
    stub_file.unlink()


def test_merge_signal_stubs_empty(tmp_path):
    assert merge_signal_stubs(tmp_path / "missing", date(2025, 1, 1)) == []


def test_write_signal_bundle_roundtrip(tmp_path):
    out = tmp_path / "signals.json"
    write_signal_bundle(out, date(2025, 1, 2), [], universe="top100", bar_source="yfinance")
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert doc["universe"] == "top100"