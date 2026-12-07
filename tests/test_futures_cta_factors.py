"""Tests for the pre-registered futures CTA factor baseline."""

import math
from datetime import date, timedelta

import pytest

from futures_cta import (
    CTABacktestEngine,
    CTACostModel,
    ContinuousFuturesData,
    FuturesBar,
    Instrument,
    MultiHorizonTSMOMStrategy,
    TSMOMConfig,
    annualized_log_carry,
    cross_sectional_tail_signals,
    ewma_annualized_volatility,
    multi_horizon_trend,
)


def test_multi_horizon_trend_direction_and_warmup():
    rising = [100.0 + i for i in range(260)]
    falling = list(reversed(rising))
    assert multi_horizon_trend(rising) == pytest.approx(1.0)
    assert multi_horizon_trend(falling) == pytest.approx(-1.0)
    assert multi_horizon_trend(rising[:70]) == pytest.approx(1.0 / 3.0)


def test_ewma_volatility_uses_trailing_returns():
    closes = [100.0]
    for i in range(1, 200):
        closes.append(closes[-1] * (1.01 if i % 2 else 0.995))
    vol = ewma_annualized_volatility(closes)
    assert vol is not None
    assert 0 < vol < 1


def test_carry_sign_is_positive_in_backwardation():
    near_expiry = date(2026, 3, 20)
    next_expiry = date(2026, 6, 19)
    backwardation = annualized_log_carry(100.0, 95.0, near_expiry, next_expiry)
    contango = annualized_log_carry(95.0, 100.0, near_expiry, next_expiry)
    assert backwardation > 0
    assert contango < 0
    assert backwardation == pytest.approx(-contango)


def test_cross_sectional_tail_signals_are_balanced():
    values = {f"C{i}": float(i) for i in range(10)}
    signals = cross_sectional_tail_signals(values, tail_fraction=0.3)
    assert sum(value == 1.0 for value in signals.values()) == 3
    assert sum(value == -1.0 for value in signals.values()) == 3
    assert sum(signals.values()) == 0
    assert cross_sectional_tail_signals({"ES": 1.0}) == {"ES": 0.0}


def _trending_bars(n: int) -> list[FuturesBar]:
    bars: list[FuturesBar] = []
    start = date(2017, 1, 1)
    for i in range(n):
        close = 100.0 + 0.08 * i + math.sin(i / 5.0)
        open_price = close - 0.02
        bars.append(
            FuturesBar(
                day=start + timedelta(days=i),
                symbol="ES",
                open=open_price,
                high=close + 1.0,
                low=open_price - 1.0,
                close=close,
                volume=10_000.0,
                open_interest=50_000.0,
            )
        )
    return bars


def test_tsmom_waits_for_full_history_and_emits_diagnostics():
    instrument = Instrument(symbol="ES", point_value=50.0, tick_size=0.25)
    data = ContinuousFuturesData({"ES": instrument}, {"ES": _trending_bars(280)})
    strategy = MultiHorizonTSMOMStrategy(
        TSMOMConfig(rebalance_interval=1, round_contracts=False)
    )
    result = CTABacktestEngine(
        data,
        strategy,
        initial_nav=10_000_000.0,
        cost_model=CTACostModel(slippage_ticks=0.0, commission_per_contract=0.0),
    ).run()

    assert result.trades
    assert result.trades[0].day > date(2017, 1, 1) + timedelta(days=252)
    assert strategy.records
    first = strategy.records[0]
    assert first.raw_signal == pytest.approx(1.0)
    assert first.vol_est > 0
    assert first.target_notional > 0
    assert first.target_contracts > 0
