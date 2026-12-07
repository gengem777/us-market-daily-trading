"""Tests for the per-contract CTA engine (real roll P&L)."""

from datetime import date, timedelta

import pytest

from futures_cta import Instrument, FuturesBar
from futures_cta.engine import CTACostModel
from futures_cta.real_engine import (
    ActiveContractSchedule,
    PerContractData,
    RealCTAContext,
    RealCTAStrategy,
    RealContractCTAEngine,
)

ES = Instrument(symbol="ES", point_value=50.0, tick_size=0.25)
NO_COST = CTACostModel(slippage_ticks=0.0, commission_per_contract=0.0)


def bars(contract, start, prices):
    out = []
    d = start
    for o, c in prices:
        hi, lo = max(o, c) + 1.0, min(o, c) - 1.0
        out.append(FuturesBar(day=d, symbol=contract, open=o, high=hi, low=lo, close=c))
        d += timedelta(days=1)
    return out


class AlwaysLongOne(RealCTAStrategy):
    def target_positions(self, ctx: RealCTAContext):
        return {"ES": 1.0}


def build(front_prices, next_prices, roll_day, start=date(2026, 1, 1)):
    data = PerContractData(
        instruments={"ES": ES},
        contracts_by_root={"ES": ["ESH6", "ESM6"]},
        bars_by_contract={
            "ESH6": bars("ESH6", start, front_prices),
            "ESM6": bars("ESM6", start, next_prices),
        },
    )
    schedule = ActiveContractSchedule(
        {"ES": [(start, "ESH6"), (roll_day, "ESM6")]}
    )
    return data, schedule


def test_roll_uses_real_contract_prices():
    # Day1 decide long. Day2 fill ESH6 at open 4000. Day2 close 4010 (+10).
    # Day3 roll: close ESH6 at ITS open 4012, open ESM6 at ITS open 4050
    # (roll spread is real, not synthetic). Day3 ESM6 close 4060.
    # PnL: ESH6: (4010-4000) + (4012-4010) = +12pt; ESM6: 4060-4050 = +10pt.
    front = [(3990, 4000), (4000, 4010), (4012, 4014)]
    nxt = [(4040, 4045), (4042, 4048), (4050, 4060)]
    data, schedule = build(front, nxt, roll_day=date(2026, 1, 3))
    engine = RealContractCTAEngine(data, schedule, AlwaysLongOne(),
                                   initial_nav=100_000, cost_model=NO_COST)
    result = engine.run()
    assert result.final_nav == pytest.approx(100_000 + (12 + 10) * 50)
    roll_trades = [t for t in result.trades if t.is_roll]
    assert [(t.contract, t.contracts_delta) for t in roll_trades] == [("ESH6", -1.0), ("ESM6", 1.0)]
    assert roll_trades[0].fill_price == pytest.approx(4012)
    assert roll_trades[1].fill_price == pytest.approx(4050)


def test_roll_pays_costs_on_both_legs():
    front = [(4000, 4000), (4000, 4000), (4000, 4000)]
    nxt = [(4000, 4000), (4000, 4000), (4000, 4000)]
    data, schedule = build(front, nxt, roll_day=date(2026, 1, 3))
    engine = RealContractCTAEngine(
        data, schedule, AlwaysLongOne(), initial_nav=100_000,
        cost_model=CTACostModel(slippage_ticks=1.0, commission_per_contract=2.0),
    )
    result = engine.run()
    # Entry leg day2: slippage 0.25*50=12.5 + comm 2. Roll day3: two legs,
    # each 12.5 slippage + 2 comm = 29 total.
    assert result.final_nav == pytest.approx(100_000 - 14.5 - 29.0)


def test_point_in_time_per_contract_history():
    front = [(4000, 4000)] * 3
    nxt = [(4000, 4000)] * 3
    data, _ = build(front, nxt, roll_day=date(2026, 1, 3))
    data.advance_to(date(2026, 1, 2))
    assert [b.day for b in data.history("ESM6")] == [date(2026, 1, 1), date(2026, 1, 2)]
    from futures_cta.data import LookAheadError
    with pytest.raises(LookAheadError):
        data.bar_on("ESH6", date(2026, 1, 3))


def test_schedule_active_contract():
    _, schedule = build([(4000, 4000)] * 3, [(4000, 4000)] * 3, roll_day=date(2026, 1, 3))
    assert schedule.active_on("ES", date(2026, 1, 2)) == "ESH6"
    assert schedule.active_on("ES", date(2026, 1, 3)) == "ESM6"
    assert schedule.active_on("ES", date(2025, 12, 31)) is None
