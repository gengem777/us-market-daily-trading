"""The equity factor definitions stay fixed, and the bar factors do not look ahead."""

import math
from datetime import date, timedelta
from pathlib import Path

import pytest

from equity_lf.factors import (
    amihud,
    beta,
    cheap,
    clv,
    coskew,
    delay,
    down_beta,
    hl_range,
    industry_peer_mean,
    intraday,
    ivol,
    ltrev_5y,
    max_21,
    near_high,
    overnight,
    res_mom,
    rev_21,
    season_5y,
    share_chg,
    skew_252,
    turnover,
    vol_shock,
    zero_vol,
)
from equity_lf import Bar, HistoricalDailyData, StrategyContext
from equity_lf.factorlib import register_price_factors
from equity_lf.strategies.mom_12_1 import momentum_12_1


ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "docs" / "factors" / "equity_factor_definitions_v0.md"


def test_library_registers_one_hundred_ids_once():
    text = LIBRARY.read_text()
    ids = [f"E{i:03d}" for i in range(1, 101)]
    for factor_id in ids:
        assert text.count(f"| {factor_id} |") == 1
    assert "0.70" in text
    assert "2018-01-01" in text and "2023-12-31" in text
    assert "2024-01-01" in text and "2025-12-31" in text
    assert "2026-01-01" in text and "2026-12-08" in text


def test_price_factors_register_in_id_order_and_omit_short_history():
    library = register_price_factors()
    assert library.names() == [f"E{i:03d}" for i in range(1, 16)]
    bars = []
    day = date(2018, 1, 1)
    for _ in range(30):
        bars.append(
            Bar(
                day=day,
                symbol="AAA",
                open=10.0,
                high=10.1,
                low=9.9,
                close=10.0,
                volume=1_000.0,
            )
        )
        day += timedelta(days=1)
    last = bars[-1]
    bars[-1] = Bar(
        day=last.day,
        symbol="AAA",
        open=10.0,
        high=12.1,
        low=9.9,
        close=12.0,
        volume=1_000.0,
    )
    short = [
        Bar(
            day=bar.day,
            symbol="NEW",
            open=bar.open,
            high=bar.high,
            low=bar.low,
            close=bar.close,
            volume=bar.volume,
        )
        for bar in bars[-5:]
    ]
    data = HistoricalDailyData({"AAA": bars, "NEW": short})
    data.advance_to(bars[-1].day)
    ctx = StrategyContext(day=bars[-1].day, data=data, equity=1.0, positions={})
    reversal = library.get("E002").exposures(ctx)
    assert reversal["AAA"] == pytest.approx(-(12.0 / 10.0 - 1.0))
    assert "NEW" not in reversal
    momentum = library.get("E001").exposures(ctx)
    assert momentum == {}


def test_e001_matches_the_frozen_momentum_formula():
    closes = [10.0] * 253
    closes[-(21 + 1)] = 12.0
    closes[-(252 + 1)] = 8.0
    assert momentum_12_1(closes) == pytest.approx(12.0 / 8.0 - 1.0)
    assert momentum_12_1(closes[:252]) is None


def test_reversal_and_long_reversal_use_only_the_named_endpoints():
    flat = [10.0] * 1261
    assert rev_21(flat) == pytest.approx(0.0)
    assert ltrev_5y(flat) == pytest.approx(0.0)
    up = flat.copy()
    up[-1] = 12.0
    assert rev_21(up) == pytest.approx(-(12.0 / 10.0 - 1.0))
    assert rev_21(up[:-1]) == pytest.approx(0.0)
    long = flat.copy()
    long[-253] = 8.0
    long[-1261] = 16.0
    assert ltrev_5y(long) == pytest.approx(-(8.0 / 16.0 - 1.0))
    assert ltrev_5y(long[:-1]) is None


def test_near_high_max_and_cheap_ignore_older_spikes():
    closes = [10.0] * 253
    closes[0] = 40.0
    closes[-1] = 8.0
    assert near_high(closes) == pytest.approx(8.0 / 10.0)
    assert cheap(closes) == pytest.approx(-math.log(8.0))
    path = [10.0] * 22
    path[-2] = 15.0
    assert max_21(path) == pytest.approx(-(15.0 / 10.0 - 1.0))
    assert max_21(path[:-1]) is None


def test_skew_is_negative_when_the_distribution_has_a_long_right_tail():
    closes = [100.0]
    for _ in range(251):
        closes.append(closes[-1] * 1.001)
    closes.append(closes[-1] * 1.5)
    assert skew_252(closes) < 0
    assert skew_252(closes[:-1]) is None


def test_open_close_split_and_range():
    opens = [10.0] * 21
    closes = [10.0] * 22
    opens[-1] = 11.0
    assert overnight(opens, closes) == pytest.approx((11.0 / 10.0 - 1.0) / 21.0)
    assert intraday(opens, closes[1:]) == pytest.approx(-((10.0 / 11.0 - 1.0) / 21.0))
    highs = [10.0] * 21
    lows = [10.0] * 21
    span_closes = [10.0] * 21
    highs[-1] = 12.0
    lows[-1] = 8.0
    span_closes[-1] = 11.0
    assert hl_range(highs, lows, span_closes) == pytest.approx(-((12.0 - 8.0) / 11.0) / 21.0)
    assert clv(highs, lows, span_closes) == pytest.approx((11.0 - 8.0) / (12.0 - 8.0))


def test_volume_factors_skip_or_reject_bad_sessions():
    volumes = [100.0] * 21
    volumes[-1] = 0.0
    assert zero_vol(volumes) == pytest.approx(1.0 / 21.0)
    assert vol_shock(volumes) == pytest.approx(-(sum(volumes[-5:]) / sum(volumes)))
    closes = [10.0] * 22
    closes[-1] = 11.0
    assert amihud(closes, [0.0] * 20 + [5.0]) == pytest.approx(abs(11.0 / 10.0 - 1.0) / (11.0 * 5.0))
    assert amihud(closes, [0.0] * 21) is None
    assert zero_vol([-1.0] * 21) is None


def test_seasonality_uses_prior_years_only():
    days: list[date] = []
    closes: list[float] = []
    for year in range(2014, 2020):
        days.append(date(year, 1, 10))
        days.append(date(year, 1, 20))
        closes.extend([10.0, 12.0 if year < 2019 else 10.0])
        if year == 2018:
            for offset in range(1, 31):
                days.append(date(2018, 6, 1) + timedelta(days=offset))
                closes.append(10.0)
    assert days[-1] == date(2019, 1, 20)
    assert season_5y(days, closes) == pytest.approx(12.0 / 10.0 - 1.0)


def test_market_factors_use_the_stated_window_and_sign():
    market = [float((i % 5) - 2) for i in range(252)]
    assert beta(market, market) == pytest.approx(-1.0)
    assert ivol(market, market) == pytest.approx(0.0)
    down_markets = [-0.01 * (i + 1) for i in range(30)]
    down = [0.01] * 222 + down_markets
    stock_down = [0.0] * 222 + [2.0 * value for value in down_markets]
    assert down_beta(stock_down, down) == pytest.approx(-2.0)
    assert down_beta([0.01] * 252, [0.01] * 252) is None
    assert coskew(stock_down, down) is not None
    lagged = [0.0] * 4 + [float((i % 5) - 2) for i in range(63)]
    stock_lag = lagged[2:65]
    market_for_delay = lagged[:67]
    assert len(stock_lag) == 63 and len(market_for_delay) == 67
    assert delay(stock_lag, market_for_delay) > 0.5


def test_residual_momentum_is_the_intercept_and_ignores_the_last_21_returns():
    market = [float((i % 5) - 2) / 100.0 for i in range(253)]
    stock = [value + 0.001 for value in market]
    assert res_mom(stock, market) == pytest.approx(0.001)
    leaked = stock.copy()
    leaked[-1] = 1.0
    leaked[-21] = 1.0
    assert res_mom(leaked, market) == pytest.approx(0.001)
    inside = stock.copy()
    inside[-253] = inside[-253] + 0.05
    assert res_mom(inside, market) != pytest.approx(0.001)


def test_peers_shares_and_missing_inputs():
    assert industry_peer_mean([1.0, 2.0, 3.0, 4.0, 5.0]) == pytest.approx(3.0)
    assert industry_peer_mean([1.0, 2.0, 3.0, 4.0]) is None
    volumes = [10.0] * 21
    shares = [100.0] * 253
    assert turnover(volumes, shares) == pytest.approx(-0.1)
    shares[-1] = 100.0 * math.e
    assert share_chg(shares) == pytest.approx(-1.0)
    assert share_chg(shares[:-1]) is None
