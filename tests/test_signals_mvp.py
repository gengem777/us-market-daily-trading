from __future__ import annotations

from datetime import date
from pathlib import Path

from us_desk.signals.engines import cta_etf_trend_50, mean_rev_5d, mom_20d_breakout
from us_desk.signals.generate import generate_all, write_stubs


def _ramp(start: float, n: int, step: float) -> list[float]:
    return [start + i * step for i in range(n)]


def test_mom_20d_breakout_emits_top_breakouts() -> None:
    # 21 days: steady up → breakout; flat → no breakout
    up = _ramp(100.0, 21, 1.0)
    # Peaked mid-window — not a 20d high at t0
    peaked = _ramp(100.0, 10, 1.0) + _ramp(109.0, 11, -0.5)
    down = _ramp(120.0, 21, -1.0)
    rows = mom_20d_breakout({"AAA": up, "BBB": peaked, "CCC": down}, top_pct=1.0)
    tickers = {r["ticker"] for r in rows}
    assert "AAA" in tickers
    assert "BBB" not in tickers
    assert all(r["signal_id"] == "mom_20d_breakout" for r in rows)
    assert all(r["asset_class"] == "equity" for r in rows)


def test_mean_rev_5d_picks_weak_but_above_sma() -> None:
    # 25 days: long uptrend then 5-day dip but still above SMA20
    base = _ramp(80.0, 20, 1.0)  # ends ~99
    dip = [98.0, 97.0, 96.0, 95.0, 94.0]  # last 5 weaker
    weak = base + dip
    strong = _ramp(80.0, 25, 1.5)  # keeps rising
    crash = _ramp(150.0, 25, -3.0)  # below SMA, excluded
    rows = mean_rev_5d({"WEAK": weak, "STRONG": strong, "CRASH": crash}, bottom_pct=0.5)
    tickers = {r["ticker"] for r in rows}
    assert "WEAK" in tickers
    assert "CRASH" not in tickers
    assert all(r["signal_id"] == "mean_rev_5d" for r in rows)


def test_cta_etf_trend_50_long_above_sma() -> None:
    above = _ramp(100.0, 50, 0.5)
    below = _ramp(150.0, 50, -1.0)
    rows = cta_etf_trend_50({"SPY": above, "TLT": below}, ["SPY", "TLT"])
    assert len(rows) == 1
    assert rows[0]["ticker"] == "SPY"
    assert rows[0]["asset_class"] == "cta"
    assert rows[0]["signal_id"] == "cta_etf_trend_50"


def test_generate_all_and_write_stubs(tmp_path: Path) -> None:
    equity = {
        "AAA": _ramp(100.0, 60, 1.0),
        "BBB": _ramp(100.0, 60, 0.1),
    }
    # Give BBB a late dip above SMA for mean-rev chance
    equity["BBB"] = _ramp(80.0, 55, 0.8) + [120.0, 119.0, 118.0, 117.0, 116.0]
    bars = {
        **equity,
        "SPY": _ramp(200.0, 60, 0.4),
        "DBC": _ramp(40.0, 60, -0.2),
    }
    cfg = {
        "cta_etfs": ["SPY", "DBC"],
        "mom_20d_breakout": {"lookback_n": 20, "top_pct": 1.0, "horizon_days": 5},
        "mean_rev_5d": {"rev_n": 5, "sma_n": 20, "bottom_pct": 1.0, "horizon_days": 3},
        "cta_etf_trend_50": {"sma_n": 50, "horizon_days": 10},
    }
    by_signal = generate_all(bars, ["AAA", "BBB"], cfg=cfg)
    assert set(by_signal) == {"mom_20d_breakout", "mean_rev_5d", "cta_etf_trend_50"}
    assert by_signal["mom_20d_breakout"]
    assert by_signal["cta_etf_trend_50"]

    as_of = date(2026, 12, 5)
    paths = write_stubs(tmp_path, as_of, by_signal, stubs_dir="data/signals/stubs")
    assert len(paths) == 3
    for path in paths:
        assert path.is_file()
        text = path.read_text(encoding="utf-8")
        assert "signal_id" in text
        assert as_of.isoformat() in text
