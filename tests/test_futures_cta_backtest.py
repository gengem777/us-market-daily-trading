"""Tests for the futures_cta event-driven backtest framework."""

from datetime import date, timedelta

import pytest

from futures_cta import (
    CTABacktestEngine,
    CTAContext,
    CTAStrategy,
    ContinuousFuturesData,
    FuturesBar,
    Instrument,
    summarize_nav_curve,
)
from futures_cta.data import LookAheadError
from futures_cta.engine import CTACostModel


ES = Instrument(symbol="ES", point_value=50.0, tick_size=0.25)


def make_bars(symbol, start, prices):
    """prices: list of (open, close)."""
    bars = []
    d = start
    for o, c in prices:
        hi, lo = max(o, c) + 1.0, min(o, c) - 1.0
        bars.append(FuturesBar(day=d, symbol=symbol, open=o, high=hi, low=lo, close=c, volume=100))
        d += timedelta(days=1)
    return bars


class AlwaysLongOne(CTAStrategy):
    def target_positions(self, ctx: CTAContext):
        return {"ES": 1.0}


class AlwaysShortTwo(CTAStrategy):
    def target_positions(self, ctx: CTAContext):
        return {"ES": -2.0}


class PeekingCTA(CTAStrategy):
    def __init__(self):
        self.max_seen_day = None

    def target_positions(self, ctx: CTAContext):
        hist = ctx.history("ES")
        if hist:
            self.max_seen_day = max(b.day for b in hist)
            assert self.max_seen_day <= ctx.day, "look-ahead: future bar visible"
        return {}


def data_from(prices, start=date(2026, 1, 1)):
    return ContinuousFuturesData({"ES": ES}, {"ES": make_bars("ES", start, prices)})


def test_history_is_point_in_time():
    data = data_from([(4000, 4010), (4010, 4020), (4020, 4030)])
    data.advance_to(date(2026, 1, 2))
    hist = data.history("ES")
    assert [b.day for b in hist] == [date(2026, 1, 1), date(2026, 1, 2)]
    with pytest.raises(LookAheadError):
        data.bar_on("ES", date(2026, 1, 3))


def test_strategy_never_sees_future_bars():
    strat = PeekingCTA()
    CTABacktestEngine(data_from([(4000, 4000)] * 8), strat).run()
    assert strat.max_seen_day == date(2026, 1, 8)


def test_long_pnl_marked_to_market():
    # Day1: decide long 1. Day2: fill at open 4000 (no costs), close 4010 -> +10pt.
    # Day3: close 4030 -> +20pt more. point_value=50 -> total +1500.
    data = data_from([(3990, 4000), (4000, 4010), (4020, 4030)])
    engine = CTABacktestEngine(
        data, AlwaysLongOne(), initial_nav=100_000,
        cost_model=CTACostModel(slippage_ticks=0.0, commission_per_contract=0.0),
    )
    result = engine.run()
    assert result.trades[0].day == date(2026, 1, 2)
    assert result.trades[0].fill_price == pytest.approx(4000)
    assert result.final_nav == pytest.approx(100_000 + (4030 - 4000) * 50)


def test_short_pnl_and_costs():
    # Short 2 filled day2 at open 4000 minus 1 tick slippage = 3999.75.
    # Day2 close 3990: pnl = -2 * (3990 - 3999.75) * 50 = +975; commission 2*2=4.
    data = data_from([(4000, 4000), (4000, 3990)])
    engine = CTABacktestEngine(
        data, AlwaysShortTwo(), initial_nav=100_000,
        cost_model=CTACostModel(slippage_ticks=1.0, commission_per_contract=2.0),
    )
    result = engine.run()
    assert result.final_nav == pytest.approx(100_000 + 975 - 4)


def test_targets_trade_next_day_not_same_day():
    data = data_from([(4000, 4000), (4100, 4100)])
    result = CTABacktestEngine(data, AlwaysLongOne(), initial_nav=100_000).run()
    # Only one trade, on day2 (day2's own decision has no day3 to fill).
    assert [t.day for t in result.trades] == [date(2026, 1, 2)]


def test_unknown_symbol_rejected():
    class BadStrategy(CTAStrategy):
        def target_positions(self, ctx):
            return {"CL": 1.0}

    with pytest.raises(KeyError):
        CTABacktestEngine(data_from([(4000, 4000)] * 2), BadStrategy()).run()


def test_roll_calendar_charges_round_trip_cost():
    # Long 1 from day2 open; day3 is a roll date -> round-trip cost charged:
    # 2 * (1 tick * 0.25 * 50 + 2.0 commission) = 2 * 14.5 = 29. Prices flat.
    data = data_from([(4000, 4000)] * 4)
    engine = CTABacktestEngine(
        data, AlwaysLongOne(), initial_nav=100_000,
        cost_model=CTACostModel(slippage_ticks=1.0, commission_per_contract=2.0),
        roll_calendar={"ES": {date(2026, 1, 3)}},
    )
    result = engine.run()
    assert len(result.roll_charges) == 1
    assert result.roll_charges[0].cost == pytest.approx(29.0)
    # Entry trade cost: slippage realized via fill (12.5) + commission (2).
    assert result.final_nav == pytest.approx(100_000 - 12.5 - 2.0 - 29.0)


def test_roll_calendar_unknown_symbol_rejected():
    with pytest.raises(KeyError):
        CTABacktestEngine(
            data_from([(4000, 4000)] * 2), AlwaysLongOne(),
            roll_calendar={"CL": {date(2026, 1, 2)}},
        )


def test_metrics_shapes():
    curve = [(date(2026, 1, 1) + timedelta(days=i), 100.0 + i) for i in range(30)]
    m = summarize_nav_curve(curve)
    assert m["total_return"] > 0
    assert m["max_drawdown"] == pytest.approx(0.0)
