"""Tests for the shared strategy-acceptance / portfolio evaluation module."""

import math
import random
from datetime import date, timedelta

import pytest

from evaluation import (
    RiskBudgetConfig,
    combine_sleeves,
    cross_asset_consistency,
    deflated_sharpe_ratio,
    evaluate,
    expected_max_sharpe,
    parameter_plateau,
    perf_stats,
    probabilistic_sharpe_ratio,
    returns_from_nav,
    split_returns,
    walk_forward_windows,
)


def business_days(start, n):
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def gaussian_returns(start, n, mu_annual, vol_annual, seed):
    rng = random.Random(seed)
    mu, sd = mu_annual / 252, vol_annual / math.sqrt(252)
    return [(d, rng.gauss(mu, sd)) for d in business_days(start, n)]


def to_nav(returns, start_day):
    nav = [(start_day, 1.0)]
    for d, r in returns:
        nav.append((d, nav[-1][1] * (1 + r)))
    return nav


def test_perf_stats_drawdown_and_round_trip():
    days = business_days(date(2020, 1, 1), 4)
    curve = [(days[0], 100.0), (days[1], 120.0), (days[2], 90.0), (days[3], 110.0)]
    stats = perf_stats(returns_from_nav(curve))
    assert stats["max_drawdown"] == pytest.approx(90 / 120 - 1)
    assert stats["longest_underwater_days"] == 2


def test_psr_is_half_at_benchmark_and_dsr_falls_with_trials():
    assert probabilistic_sharpe_ratio(0.05, 1000, sr_benchmark=0.05) == pytest.approx(0.5)
    assert expected_max_sharpe(100, 0.001) > expected_max_sharpe(10, 0.001) > 0
    sr = 1.0 / math.sqrt(252)
    few = deflated_sharpe_ratio(sr, 2520, 2, 0.5**2 / 252)
    many = deflated_sharpe_ratio(sr, 2520, 500, 0.5**2 / 252)
    assert few > many


def test_split_and_walk_forward_never_touch_held_out():
    rets = gaussian_returns(date(2017, 1, 2), 800, 0.1, 0.1, 1)
    ins, oos = split_returns(rets)
    assert max(d for d, _ in ins) < date(2019, 1, 1) <= min(d for d, _ in oos)
    wins = walk_forward_windows(2010, 2018, train_years=5)
    assert [w.test_start.year for w in wins] == [2015, 2016, 2017, 2018]
    assert all(w.train_end < w.test_start for w in wins)
    assert all(w.test_end < date(2019, 1, 1) for w in wins)


def test_plateau_flags_isolated_spike():
    flat = {(i, j): 1.0 for i in range(3) for j in range(3)}
    spike = {k: 0.1 for k in flat}
    spike[(1, 1)] = 1.5
    assert parameter_plateau(flat, (1, 1))["plateau_ratio"] == pytest.approx(1.0)
    assert parameter_plateau(spike, (1, 1))["plateau_ratio"] < 0.2


def test_cross_asset_consistency():
    ca = cross_asset_consistency({"rates": 0.6, "fx": 0.4, "commods": -0.1})
    assert ca["positive_share"] == pytest.approx(2 / 3)


def test_combine_sleeves_has_no_same_day_lookahead():
    a = gaussian_returns(date(2015, 1, 1), 400, 0.05, 0.10, 2)
    b = gaussian_returns(date(2015, 1, 1), 400, 0.05, 0.30, 3)
    _, scales = combine_sleeves({"a": a, "b": b})
    shocked_a = list(a)
    d300, r300 = shocked_a[300]
    shocked_a[300] = (d300, r300 + 0.5)
    _, scales2 = combine_sleeves({"a": shocked_a, "b": b})
    assert scales[300] == scales2[300]       # today's return cannot move today's scale
    assert scales[301] != scales2[301]


def test_combine_sleeves_hits_vol_target_and_balances_risk():
    a = gaussian_returns(date(2010, 1, 1), 2000, 0.0, 0.05, 4)
    b = gaussian_returns(date(2010, 1, 1), 2000, 0.0, 0.40, 5)
    cfg = RiskBudgetConfig(dd_brake_start=-1.0, dd_brake_full=-1.1)
    port, scales = combine_sleeves({"a": a, "b": b}, cfg=cfg)
    vol = perf_stats(port[200:])["ann_vol"]
    assert 0.08 < vol < 0.12
    last = scales[-1][1]
    assert last["a"] / last["b"] == pytest.approx(8.0, rel=0.3)


def test_evaluate_passes_robust_strategy_and_fails_lucky_noise():
    start = date(2010, 1, 1)
    good = gaussian_returns(start, 252 * 14, 0.15, 0.10, 6)
    report = evaluate("good", to_nav(good, start - timedelta(days=1)), n_trials=5,
                      cross_asset_sharpes={"a": 1.2, "b": 0.9, "c": 1.0})
    assert report.passed, report.checks
    assert "样本外" in report.to_markdown()

    noise = gaussian_returns(start, 252 * 14, 0.0, 0.10, 7)
    bad = evaluate("noise", to_nav(noise, start - timedelta(days=1)), n_trials=200)
    assert not bad.passed
    assert not bad.checks["DSR"]


def test_evaluate_accepts_futures_cta_engine_output():
    from futures_cta import CTABacktestEngine, CTAStrategy, ContinuousFuturesData, FuturesBar, Instrument

    days = business_days(date(2017, 6, 1), 600)
    rng = random.Random(8)
    px, bars = 100.0, []
    for d in days:
        o = px
        px = max(1.0, px * (1 + rng.gauss(0.0003, 0.01)))
        bars.append(FuturesBar(d, "ES", o, max(o, px) + 0.5, min(o, px) - 0.5, px))
    data = ContinuousFuturesData({"ES": Instrument("ES", 50.0, 0.25)}, {"ES": bars})

    class Trend(CTAStrategy):
        def target_positions(self, ctx):
            h = ctx.history("ES", 21)
            if len(h) < 21:
                return {}
            return {"ES": 1.0 if h[-1].close > h[0].close else -1.0}

    result = CTABacktestEngine(data, Trend(), initial_nav=1_000_000).run()
    report = evaluate("es_trend", result.nav_curve, n_trials=1)
    assert report.research["n_days"] > 0 and report.held_out["n_days"] > 0
