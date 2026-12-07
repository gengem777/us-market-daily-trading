"""Tests for the multi-horizon TSMOM strategy class and research-only tuning."""

import math
import random
from datetime import date, timedelta

import pytest

from evaluation import evaluate, plateau_argmax, run_grid
from futures_cta import (
    CTABacktestEngine,
    ContinuousFuturesData,
    FuturesBar,
    Instrument,
    MultiHorizonTSMOMStrategy,
    TSMOMConfig,
    ewma_annualized_volatility,
    multi_horizon_trend,
)
from futures_cta.engine import CTACostModel


def business_days(start, n):
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def trending_bars(symbol, days, drift, vol, seed, start_px=100.0):
    rng = random.Random(seed)
    px, bars = start_px, []
    for d in days:
        o = px
        px = px * math.exp(rng.gauss(drift, vol))
        bars.append(FuturesBar(d, symbol, o, max(o, px) * 1.001, min(o, px) * 0.999, px))
    return bars


INSTR = {s: Instrument(s, 50.0, 0.25) for s in ("A", "B")}


def test_signal_is_equal_weight_vote():
    closes = [float(x) for x in range(1, 300)]
    assert multi_horizon_trend(closes, (63, 126, 252)) == 1.0
    closes = closes[:-1] + [closes[-64] - 0.5]  # below 3m-ago, above 6m/12m-ago
    assert multi_horizon_trend(closes, (63, 126, 252)) == pytest.approx(1 / 3)
    short = [float(x) for x in range(1, 100)]
    # 63-day sign is known; 126 and 252 stay at zero until observable.
    assert multi_horizon_trend(short, (63, 126, 252)) == pytest.approx(1 / 3)


def test_ewma_vol_matches_constant_vol():
    closes = [100.0]
    for ret in [0.01, -0.01] * 500:
        closes.append(closes[-1] * (1.0 + ret))
    vol = ewma_annualized_volatility(closes, center_of_mass=60)
    assert vol == pytest.approx(0.01 * math.sqrt(252), rel=1e-2)


def test_sizing_hits_instrument_risk_unit():
    days = business_days(date(2015, 1, 1), 400)
    data = ContinuousFuturesData({"A": INSTR["A"]}, {"A": trending_bars("A", days, 0.001, 0.01, 1)})
    strat = MultiHorizonTSMOMStrategy(
        TSMOMConfig(annual_vol_target=0.10, rebalance_interval=1, round_contracts=False)
    )
    data.advance_to(days[-1])

    from futures_cta.strategy import CTAContext
    ctx = CTAContext(day=days[-1], data=data, nav=1_000_000.0, positions={})
    contracts = strat.target_positions(ctx)["A"]
    closes = [b.close for b in data.history("A", 253)]
    vol = ewma_annualized_volatility(closes, center_of_mass=60)
    signal = multi_horizon_trend(closes, (63, 126, 252))
    implied_risk = abs(contracts) * closes[-1] * 50.0 * vol / 1_000_000.0
    assert implied_risk == pytest.approx(0.10 * abs(signal), rel=1e-9)


def test_rebalance_calendar_holds_position_between_dates():
    """Baseline rebalances every 5 sessions. There is no ±10% no-trade band."""
    days = business_days(date(2015, 1, 1), 400)
    data = ContinuousFuturesData({"A": INSTR["A"]}, {"A": trending_bars("A", days, 0.001, 0.01, 1)})
    data.advance_to(days[-1])
    from futures_cta.strategy import CTAContext
    strat = MultiHorizonTSMOMStrategy(TSMOMConfig(rebalance_interval=5, round_contracts=False))
    target = strat.target_positions(CTAContext(days[-1], data, 1_000_000.0, {}))["A"]
    held = strat.target_positions(CTAContext(days[-1], data, 1_000_000.0, {"A": target * 1.05}))["A"]
    assert held == pytest.approx(target * 1.05)
    # Next scheduled rebalance replaces the held size, including a 5% gap.
    for _ in range(3):
        strat.target_positions(CTAContext(days[-1], data, 1_000_000.0, {"A": target * 1.05}))
    refreshed = strat.target_positions(CTAContext(days[-1], data, 1_000_000.0, {"A": target * 1.05}))["A"]
    assert refreshed == pytest.approx(target)


def test_tsmom_profits_on_persistent_trends_and_runs_on_engine():
    days = business_days(date(2012, 1, 2), 252 * 9)
    bars = {
        "A": trending_bars("A", days, 0.0008, 0.01, 2),
        "B": trending_bars("B", days, -0.0008, 0.01, 3),
    }
    data = ContinuousFuturesData({s: Instrument(s, 50.0, 0.01) for s in bars}, bars)
    res = CTABacktestEngine(data, MultiHorizonTSMOMStrategy(), initial_nav=10_000_000,
                            cost_model=CTACostModel(slippage_ticks=1, commission_per_contract=2)).run()
    report = evaluate("tsmom_synthetic", res.nav_curve, n_trials=1)
    assert report.research["sharpe"] > 0.5


def test_run_grid_never_scores_held_out_days():
    seen_after_cutoff = []

    def run(params, cutoff):
        days = business_days(date(2017, 1, 2), 600)  # extends past 2019
        nav, curve = 1.0, []
        for i, d in enumerate(days):
            if d >= cutoff:
                seen_after_cutoff.append(d)
                nav *= 1.5  # would dominate the score if it leaked
            else:
                nav *= 1 + params["x"] * (0.001 if i % 2 else -0.0005)
            curve.append((d, nav))
        return curve

    grid = run_grid({"x": [0.5, 1.0, 2.0]}, run)
    assert grid.n_trials == 3
    assert all(s < 10 for s in grid.sharpe_by_index.values())


def test_plateau_argmax_prefers_region_over_spike():
    scores = {(0,): 0.1, (1,): 1.6, (2,): 0.1, (3,): 0.9, (4,): 1.0, (5,): 0.9, (6,): 0.2}
    assert max(scores, key=scores.get) == (1,)   # raw argmax picks the spike
    assert plateau_argmax(scores) == (4,)
