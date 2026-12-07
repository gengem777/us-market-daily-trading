"""The S&P train cache is a current snapshot and cannot see 2024."""

from datetime import date
from pathlib import Path

import pytest

from equity_lf import Bar, HistoricalDailyData, StrategyContext
from equity_lf.factorlib.sp500_cache import (
    Member,
    SnapshotDescriptors,
    assert_train_fetch,
    bars_from_records,
    choose_shares,
    fit_ohlc,
    load_bars,
    load_membership,
    parse_constituents,
    write_membership,
    yahoo_symbol,
)
from equity_lf.factorlib.train_ic import main, run_train


def _wiki(rows: int) -> str:
    body = ["<table id='constituents'>", "<tr><th>Symbol</th><th>Security</th><th>GICS Sector</th><th>GICS Sub-Industry</th></tr>"]
    body.append("<tr><td>BRK.B</td><td>Berkshire</td><td>Financials</td><td>Multi-Sector</td></tr>")
    for i in range(rows - 1):
        body.append(f"<tr><td>T{i:03d}</td><td>Name {i}</td><td>Industrials</td><td>Tools</td></tr>")
    body.append("</table>")
    return "".join(body)


def test_constituents_use_yahoo_class_share_symbols():
    parsed = parse_constituents(_wiki(401))
    assert parsed[0]["ticker"] == "BRK-B"
    assert parsed[0]["sector"] == "Financials"
    assert len(parsed) == 401
    assert yahoo_symbol("brk.b") == "BRK-B"


def test_short_table_is_rejected():
    with pytest.raises(ValueError, match="expected the S&P 500"):
        parse_constituents(_wiki(10))


def test_share_choice_prefers_float_then_outstanding_then_cap():
    assert choose_shares({"float_shares": 3, "shares_outstanding": 9, "market_cap": 100, "price": 2}) == (3.0, "float_shares")
    assert choose_shares({"float_shares": None, "shares_outstanding": 9, "market_cap": 100, "price": 2}) == (9.0, "shares_outstanding")
    assert choose_shares({"float_shares": None, "shares_outstanding": None, "market_cap": 100, "price": 2}) == (50.0, "market_cap_over_price")
    assert choose_shares({"float_shares": None, "shares_outstanding": None, "market_cap": None, "price": None}) == (None, "")


def test_fetch_refuses_validation_dates():
    assert_train_fetch(date(2013, 1, 1), date(2024, 1, 1))
    with pytest.raises(ValueError, match="validation"):
        assert_train_fetch(date(2013, 1, 1), date(2024, 1, 2))


def test_late_and_inverted_bars_do_not_enter_the_cache():
    bars, late, invalid = bars_from_records(
        "AAA",
        [
            {"date": "2018-01-02", "open": "10", "high": "11", "low": "9", "close": "10.5", "volume": "1"},
            {"date": "2024-01-02", "open": "10", "high": "11", "low": "9", "close": "10", "volume": "1"},
            {"date": "2018-01-03", "open": "1", "high": "1", "low": "2", "close": "1", "volume": "1"},
        ],
    )
    assert late == 1
    assert invalid == 1
    assert [bar.day for bar in bars] == [date(2018, 1, 2)]
    assert fit_ohlc(1, 1, 2, 1) is None


def test_membership_roundtrip_and_descriptor_uses_that_days_close(tmp_path: Path):
    as_of = date(2026, 12, 8)
    members = [
        Member("AAA", "A", "Tech", "Software", 10.0, "float_shares", as_of),
        Member("BBB", "B", "", "Missing", 10.0, "float_shares", as_of),
        Member("CCC", "C", "Tech", "Software", None, "", as_of),
    ]
    path = tmp_path / "sp500_asof_2026-12-08.csv"
    write_membership(path, members)
    loaded = load_membership(path)
    assert [member.ticker for member in loaded] == ["AAA", "BBB", "CCC"]
    assert loaded[2].float_shares is None

    data = HistoricalDailyData(
        {
            "AAA": [
                Bar(date(2018, 1, 2), "AAA", 4, 6, 4, 5, 1),
                Bar(date(2018, 1, 3), "AAA", 8, 10, 8, 9, 1),
            ],
            "BBB": [Bar(date(2018, 1, 2), "BBB", 4, 6, 4, 5, 1)],
            "CCC": [Bar(date(2018, 1, 2), "CCC", 4, 6, 4, 5, 1)],
        }
    )
    data.advance_to(date(2018, 1, 2))
    view = SnapshotDescriptors(loaded).on(
        StrategyContext(day=date(2018, 1, 2), data=data, equity=1.0, positions={})
    )
    assert view.float_cap == {"AAA": pytest.approx(50.0)}
    assert view.industry == {"AAA": "Tech"}
    assert view.log_float_cap["AAA"] == pytest.approx(__import__("math").log(50.0))

    data.advance_to(date(2018, 1, 3))
    later = SnapshotDescriptors(loaded).on(
        StrategyContext(day=date(2018, 1, 3), data=data, equity=1.0, positions={})
    )
    assert later.float_cap["AAA"] == pytest.approx(90.0)


def test_run_scores_train_only_and_drops_a_later_bar(tmp_path: Path):
    as_of = date(2026, 12, 8)
    members = [
        Member(f"S{i:02d}", f"N{i}", "Tech" if i < 20 else "Health", "Sub", 100.0, "float_shares", as_of)
        for i in range(40)
    ]
    universe = tmp_path / "universe.csv"
    write_membership(universe, members)
    bars = tmp_path / "bars"
    for member in members:
        symbol = member.ticker
        series = []
        for offset, close in enumerate((10.0, 10.5, 11.0, 12.0), start=2):
            series.append(
                {
                    "date": date(2018, 1, offset).isoformat(),
                    "open": str(close),
                    "high": str(close),
                    "low": str(close),
                    "close": str(close),
                    "volume": "100",
                }
            )
        series.append(
            {"date": "2024-06-03", "open": "99", "high": "99", "low": "99", "close": "99", "volume": "1"}
        )
        path = bars / f"{symbol}.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "date,open,high,low,close,volume\n"
            + "\n".join(
                f"{row['date']},{row['open']},{row['high']},{row['low']},{row['close']},{row['volume']}"
                for row in series
            )
            + "\n",
            encoding="utf-8",
        )
    loaded = load_bars(bars, [member.ticker for member in members])
    assert loaded.dropped_late == 40
    assert date(2024, 6, 3) not in loaded.data.trading_days()

    out = tmp_path / "report.md"
    text = run_train(universe, bars)
    out.write_text(text, encoding="utf-8")
    assert "not an all-market Rank IC" in text
    assert "Validation and test were not opened" in text
    assert "E001" in text
    assert "| validation |" not in text
    assert "| test |" not in text
    assert main(["run", "--universe", str(universe), "--bars", str(bars), "--out", str(out)]) == 0
    assert "not an all-market Rank IC" in out.read_text(encoding="utf-8")
