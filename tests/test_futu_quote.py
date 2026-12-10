"""Futu quote rows become closed bars. Unfinished bars and trade APIs stay out."""

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from us_desk.data.futu_quote import (
    bars_from_rows,
    history_request,
    parse_end,
)

ET = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "src" / "us_desk" / "data" / "futu_quote.py").read_text(encoding="utf-8")


def _row(time_key: str, close: float = 10.0) -> dict:
    return {
        "time_key": time_key,
        "open": 10.0,
        "high": 11.0,
        "low": 9.0,
        "close": close,
        "volume": 100,
    }


def test_one_minute_time_key_is_the_bar_end():
    end = parse_end("2025-04-04 09:31:00")
    bars, omitted = bars_from_rows(
        "us.aapl",
        "1m",
        [_row("2025-04-04 09:31:00", close=10.5)],
        as_of=end,
    )
    assert omitted == 0
    assert bars[0].symbol == "US.AAPL"
    assert bars[0].end == datetime(2025, 4, 4, 9, 31, tzinfo=ET)
    assert bars[0].start == datetime(2025, 4, 4, 9, 30, tzinfo=ET)
    assert bars[0].close == 10.5


def test_a_bar_that_has_not_ended_is_omitted():
    as_of = datetime(2025, 4, 4, 9, 31, tzinfo=ET)
    bars, omitted = bars_from_rows(
        "US.AAPL",
        "5m",
        [
            _row("2025-04-04 09:30:00"),
            _row("2025-04-04 09:35:00"),
        ],
        as_of=as_of,
    )
    assert [bar.end.strftime("%H:%M") for bar in bars] == ["09:30"]
    assert omitted == 1
    assert bars[0].start.strftime("%H:%M") == "09:25"


def test_dirty_prices_and_naive_clocks_are_rejected():
    as_of = datetime(2025, 4, 4, 16, 0, tzinfo=ET)
    bars, omitted = bars_from_rows(
        "US.AAPL",
        "1m",
        [_row("2025-04-04 09:31:00") | {"close": 130.0, "high": 121.6, "low": 121.6, "open": 121.6}],
        as_of=as_of,
    )
    assert bars == []
    assert omitted == 1
    with pytest.raises(ValueError, match="timezone"):
        bars_from_rows("US.AAPL", "1m", [], as_of=datetime(2025, 4, 4, 16, 0))


def test_history_request_is_regular_hours_and_unadjusted():
    request = history_request("US.AAPL", "15m", "2025-04-04", "2025-04-05")
    assert request["ktype"] == "K_15M"
    assert request["autype"] == "NONE"
    assert request["session"] == "RTH"
    assert request["extended_time"] is False
    with pytest.raises(ValueError, match="US"):
        history_request("HK.00700", "1m", "2025-04-04", "2025-04-05")
    with pytest.raises(ValueError, match="interval"):
        history_request("US.AAPL", "1d", "2025-04-04", "2025-04-05")


def test_module_does_not_reference_trade_login():
    lowered = SOURCE.lower()
    for banned in ("opensectradecontext", "unlock_trade", "place_order", "trade_password", "acc_id"):
        assert banned not in lowered
