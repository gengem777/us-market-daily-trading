"""Tests for the frozen cross-sectional 12-1 momentum baseline."""

from datetime import date, timedelta

import pytest

from equity_lf import (
    Bar,
    CrossSectionalMom12_1,
    EquityBacktestEngine,
    HistoricalDailyData,
    Mom12_1Config,
    StrategyContext,
    momentum_12_1,
)
from equity_lf.execution import CostModel


def test_default_spec_is_frozen():
    cfg = Mom12_1Config()
    assert cfg.lookback == 252
    assert cfg.skip == 21
    assert cfg.top_fraction == 0.2
    assert cfg.min_names == 5
    assert cfg.min_price == 5.0


def test_momentum_skips_the_last_month():
    closes = [float(i) for i in range(1, 255)]
    # P[t-21] / P[t-252] - 1, with t = last point (254).
    recent = closes[-(21 + 1)]
    past = closes[-(252 + 1)]
    assert momentum_12_1(closes) == pytest.approx(recent / past - 1.0)
    assert momentum_12_1(closes[:100]) is None


def _bars(symbol, start, closes):
    bars = []
    day = start
    prev = closes[0]
    for close in closes:
        bars.append(
            Bar(
                day=day,
                symbol=symbol,
                open=prev,
                high=max(prev, close) + 0.1,
                low=min(prev, close) - 0.1,
                close=close,
                volume=1_000_000,
            )
        )
        prev = close
        day += timedelta(days=1)
    return bars


def test_long_only_top_slice_and_month_hold():
    start = date(2018, 1, 1)
    n = 40
    # WIN climbs; others are flat. Short windows so the test stays small.
    closes = {
        "WIN": [10.0 + i for i in range(n)],
        "B": [20.0] * n,
        "C": [20.0] * n,
        "D": [20.0] * n,
        "E": [20.0] * n,
    }
    data = HistoricalDailyData({s: _bars(s, start, px) for s, px in closes.items()})
    formed = start + timedelta(days=20)  # 21 bars, still January
    assert formed.month == start.month
    data.advance_to(formed)
    strat = CrossSectionalMom12_1(
        Mom12_1Config(lookback=20, skip=5, top_fraction=0.2, min_names=5, min_price=5)
    )
    ctx = StrategyContext(formed, data, equity=100_000, positions={})
    weights = strat.target_weights(ctx)
    assert weights == {"WIN": 1.0}
    assert strat.records[-1].symbol == "WIN"
    assert max(bar.day for bar in ctx.history("WIN")) == formed

    held = strat.target_weights(
        StrategyContext(formed, data, equity=100_000, positions={"WIN": 10.0})
    )
    mark = data.latest("WIN").close
    assert held == {"WIN": pytest.approx(10.0 * mark / 100_000)}
    assert len(strat.records) == 1


def test_next_month_reforms_and_engine_fills_next_open():
    start = date(2018, 1, 1)
    # Formation uses lookback 20 / skip 5, so the first usable day is index 20
    # (21 Jan). That day's score is close[15] / close[0]. The 1 Feb score is
    # close[20] / close[5], which no longer sees WIN's spike.
    n = 25
    win = [10.0] * 15 + [40.0] + [10.0] * 9
    lead = [20.0] * 16 + [24.0, 28.0, 32.0, 36.0, 40.0, 40.0, 40.0, 40.0, 40.0]
    assert len(win) == n and len(lead) == n
    symbols = ("WIN", "B", "C", "D", "E")
    series = {s: [30.0] * n for s in symbols}
    series["WIN"] = win
    series["B"] = lead
    data_bars = {s: _bars(s, start, px) for s, px in series.items()}
    feb = date(2018, 2, 1)
    for symbol, bars in data_bars.items():
        last = bars[-1].close
        bars.append(
            Bar(
                day=feb,
                symbol=symbol,
                open=last,
                high=last + 0.1,
                low=last - 0.1,
                close=last,
                volume=1_000_000,
            )
        )
    strat = CrossSectionalMom12_1(
        Mom12_1Config(lookback=20, skip=5, top_fraction=0.2, min_names=5)
    )
    result = EquityBacktestEngine(
        HistoricalDailyData(data_bars),
        strat,
        initial_cash=100_000,
        cost_model=CostModel(commission_bps=1.0, slippage_bps=2.0),
    ).run()
    january_signals = [s for s in result.signals if s.decision_day.month == 1 and s.target_weights]
    assert january_signals
    assert set(january_signals[0].target_weights) == {"WIN"}
    assert result.fills[0].day > january_signals[0].decision_day
    assert result.fills[0].symbol == "WIN"
    feb_signals = [s for s in result.signals if s.decision_day == feb]
    assert feb_signals[0].target_weights
    assert "B" in feb_signals[0].target_weights
