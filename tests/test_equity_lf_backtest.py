"""Tests for the equity_lf event-driven backtest framework."""

from datetime import date, timedelta

import pytest

from equity_lf import (
    Bar,
    EquityBacktestEngine,
    EquityStrategy,
    HistoricalDailyData,
    StrategyContext,
    summarize_equity_curve,
)
from equity_lf.data import LookAheadError
from equity_lf.execution import CostModel


def make_bars(symbol, start, prices):
    """prices: list of (open, close); high/low derived."""
    bars = []
    d = start
    for o, c in prices:
        hi, lo = max(o, c) + 0.5, min(o, c) - 0.5
        bars.append(Bar(day=d, symbol=symbol, open=o, high=hi, low=lo, close=c, volume=1000))
        d += timedelta(days=1)
    return bars


class BuyAndHold(EquityStrategy):
    def target_weights(self, ctx: StrategyContext):
        return {"AAA": 1.0}


class PeekingStrategy(EquityStrategy):
    """Tries to read more history than has been released."""

    def __init__(self):
        self.max_seen_day = None

    def target_weights(self, ctx: StrategyContext):
        hist = ctx.history("AAA")  # all released bars
        if hist:
            self.max_seen_day = max(b.day for b in hist)
            assert self.max_seen_day <= ctx.day, "look-ahead: future bar visible"
        return {}


def test_history_is_point_in_time():
    bars = make_bars("AAA", date(2026, 1, 1), [(100, 101), (101, 102), (102, 103)])
    data = HistoricalDailyData({"AAA": bars})
    data.advance_to(date(2026, 1, 2))
    hist = data.history("AAA")
    assert [b.day for b in hist] == [date(2026, 1, 1), date(2026, 1, 2)]
    with pytest.raises(LookAheadError):
        data.bar_on("AAA", date(2026, 1, 3))


def test_strategy_never_sees_future_bars():
    bars = make_bars("AAA", date(2026, 1, 1), [(100, 101)] * 10)
    strat = PeekingStrategy()
    EquityBacktestEngine(HistoricalDailyData({"AAA": bars}), strat).run()
    assert strat.max_seen_day == date(2026, 1, 10)


def test_signal_fills_at_next_open_with_slippage():
    prices = [(100, 100), (110, 115), (115, 120)]
    bars = make_bars("AAA", date(2026, 1, 1), prices)
    engine = EquityBacktestEngine(
        HistoricalDailyData({"AAA": bars}),
        BuyAndHold(),
        initial_cash=100_000,
        cost_model=CostModel(commission_bps=0.0, slippage_bps=10.0),
    )
    result = engine.run()
    # Signal on day1 close -> fill day2 at open 110 plus 10bps slippage.
    first_fill = result.fills[0]
    assert first_fill.day == date(2026, 1, 2)
    assert first_fill.fill_price == pytest.approx(110 * 1.001)


def test_buy_and_hold_equity_math():
    prices = [(100, 100), (100, 100), (100, 110)]
    bars = make_bars("AAA", date(2026, 1, 1), prices)
    engine = EquityBacktestEngine(
        HistoricalDailyData({"AAA": bars}),
        BuyAndHold(),
        initial_cash=100_000,
        cost_model=CostModel(commission_bps=0.0, slippage_bps=0.0),
    )
    result = engine.run()
    # Filled day2 at 100 with full equity -> 1000 shares; day3 close 110.
    assert result.final_equity == pytest.approx(110_000)


def test_gross_leverage_cap():
    class Levered(EquityStrategy):
        def target_weights(self, ctx):
            return {"AAA": 3.0}

    bars = make_bars("AAA", date(2026, 1, 1), [(100, 100)] * 3)
    with pytest.raises(ValueError, match="gross exposure"):
        EquityBacktestEngine(HistoricalDailyData({"AAA": bars}), Levered()).run()


def test_metrics_shapes():
    curve = [(date(2026, 1, 1) + timedelta(days=i), 100.0 * (1.001 ** i)) for i in range(50)]
    m = summarize_equity_curve(curve)
    assert m["total_return"] > 0
    assert m["sharpe"] > 0
    assert m["max_drawdown"] == pytest.approx(0.0)
