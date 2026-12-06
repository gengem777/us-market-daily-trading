from datetime import date

from us_desk.book import apply_book, format_eod_line


def test_apply_book_dual_sleeve_equal_weight():
    prior = {
        "nav_usd": 100_000,
        "cash_usd": 100_000,
        "positions": [],
        "meta": {},
    }
    signals = [
        {
            "signal_id": "mom_20d_breakout",
            "asset_class": "equity",
            "ticker": "AAPL",
            "side": "long",
            "score": 0.9,
        },
        {
            "signal_id": "value_z_v0",
            "asset_class": "equity",
            "ticker": "MSFT",
            "side": "long",
            "score": 0.8,
        },
        {
            "signal_id": "cta_spy_trend_v0",
            "asset_class": "cta",
            "ticker": "SPY",
            "side": "long",
            "score": 1.0,
        },
    ]
    book, trades, line = apply_book(
        date(2025, 12, 5),
        signals,
        prior,
        top100={"AAPL", "MSFT", "NVDA"},
    )
    sleeves = {p["sleeve"] for p in book["positions"]}
    assert sleeves == {"equity", "cta"}
    equity = [p for p in book["positions"] if p["sleeve"] == "equity"]
    assert len(equity) == 2
    # 70% sleeve / 2 names = 35%, clamped to 10% single-name cap → 20% equity total
    assert all(abs(p["weight"] - 0.10) < 1e-9 for p in equity)
    assert abs(sum(p["weight"] for p in equity) - 0.20) < 1e-9
    cta = [p for p in book["positions"] if p["sleeve"] == "cta"]
    assert cta[0]["ticker"] == "SPY" and cta[0]["weight"] == 0.20
    assert any(t["action"] == "enter" for t in trades)
    assert line.startswith("EOD 2025-12-05")
    assert "logic_changed=no" in line


def test_risk_off_blocks_new_equity():
    prior = {
        "nav_usd": 100_000,
        "cash_usd": 100_000,
        "positions": [],
        "meta": {},
    }
    signals = [
        {
            "signal_id": "mom_20d_breakout",
            "asset_class": "equity",
            "ticker": "AAPL",
            "side": "long",
            "score": 1.0,
        },
        {
            "signal_id": "cta_spy_trend_v0",
            "asset_class": "cta",
            "ticker": "SPY",
            "side": "long",
            "score": 1.0,
        },
    ]
    book, _, _ = apply_book(
        date(2025, 12, 5),
        signals,
        prior,
        brief={"macro_bias": "risk-off"},
        top100={"AAPL"},
    )
    assert not any(p["sleeve"] == "equity" for p in book["positions"])
    assert any(p["sleeve"] == "cta" for p in book["positions"])


def test_format_eod_line_flat_cta():
    line = format_eod_line(
        {
            "as_of_date": "2025-01-02",
            "nav_usd": 100_000,
            "cash_usd": 100_000,
            "positions": [],
            "meta": {"signal_count": 0, "logic_changed": False},
        }
    )
    assert "CTA: flat" in line
