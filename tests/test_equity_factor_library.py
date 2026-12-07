"""Equity factor library: processing, Rank IC, independence, sample cuts."""

from datetime import date, timedelta

import pytest

from equity_lf import Bar, HistoricalDailyData, StrategyContext
from equity_lf.data import LookAheadError
from equity_lf.factorlib import (
    TEST_START,
    TRAIN_START,
    VALIDATION_START,
    CrossSectionalFactor,
    DescriptorView,
    Descriptors,
    FactorLibrary,
    neutralize,
    prepare_exposures,
    rank_ic,
    run_factor_test,
    sample_of,
)
from equity_lf.factorlib.stats import winsorize_mad


def _bars(symbol, start, closes, opens=None):
    bars = []
    day = start
    prev = closes[0]
    for i, close in enumerate(closes):
        open_ = prev if opens is None else opens[i]
        bars.append(
            Bar(
                day=day,
                symbol=symbol,
                open=open_,
                high=max(open_, close) + 0.1,
                low=min(open_, close) - 0.1,
                close=close,
                volume=1_000_000,
            )
        )
        prev = close
        day += timedelta(days=1)
    return bars


class _Score(CrossSectionalFactor):
    def __init__(self, name, scores):
        self._name = name
        self._scores = scores

    @property
    def name(self) -> str:
        return self._name

    def exposures(self, ctx: StrategyContext) -> dict[str, float]:
        return dict(self._scores)


class _Snooper(CrossSectionalFactor):
    @property
    def name(self) -> str:
        return "snooper"

    def exposures(self, ctx: StrategyContext) -> dict[str, float]:
        ctx.data.bar_on("A", ctx.day + timedelta(days=1))
        return {"A": 1.0}


class _FlatCaps(Descriptors):
    def on(self, ctx: StrategyContext) -> DescriptorView:
        symbols = ctx.symbols()
        return DescriptorView(
            industry={symbol: "tech" for symbol in symbols},
            log_float_cap={symbol: 1.0 for symbol in symbols},
            float_cap={symbol: 1.0 for symbol in symbols},
        )


def test_rank_ic_is_spearman_on_the_intersection():
    ic = rank_ic({"A": 1, "B": 2, "C": 3, "Z": 9}, {"A": 10, "B": 20, "C": 30})
    assert ic == pytest.approx(1.0)
    assert rank_ic({"A": 1, "B": 1}, {"A": 5, "B": 5}) is None


def test_winsorize_and_neutralize():
    clipped = winsorize_mad({"A": 1.0, "B": 2.0, "C": 3.0, "D": 100.0})
    assert clipped["D"] < 100.0
    residual = neutralize(
        {"A": 1.0, "B": 2.0, "C": 3.0}, {"size": {"A": 1.0, "B": 2.0, "C": 3.0}}
    )
    assert all(abs(value) < 1e-8 for value in residual.values())


def test_sample_cuts_do_not_overlap():
    assert sample_of(date(2017, 12, 31)) is None
    assert sample_of(TRAIN_START) == "train"
    assert sample_of(date(2023, 12, 31)) == "train"
    assert sample_of(VALIDATION_START) == "validation"
    assert sample_of(date(2025, 12, 31)) == "validation"
    assert sample_of(TEST_START) == "test"
    assert sample_of(date(2026, 12, 8)) == "test"
    assert sample_of(date(2026, 12, 9)) is None


def test_processed_factor_rank_ic_and_a_copy_is_redundant():
    start = date(2018, 1, 1)
    # Horizon 2: enter on the next open, exit on the open two sessions later.
    opens = {
        "A": [10.0, 10.0, 12.0],
        "B": [10.0, 10.0, 10.0],
        "C": [10.0, 10.0, 8.0],
    }
    closes = {symbol: [10.0, px[1], px[2]] for symbol, px in opens.items()}
    data = HistoricalDailyData(
        {
            symbol: _bars(symbol, start, closes[symbol], opens[symbol])
            for symbol in opens
        }
    )
    library = FactorLibrary()
    library.register(_Score("mom", {"A": 3.0, "B": 2.0, "C": 1.0}))
    library.register(_Score("mom_copy", {"A": 6.0, "B": 4.0, "C": 2.0}))
    report = run_factor_test(
        library, data, _FlatCaps(), horizons=(2,), min_names=3, groups=3
    )
    train = report.factors[0].splits[0]
    assert train.split == "train"
    score = train.horizons[0]
    assert score.n == 1
    assert score.ic.mean == pytest.approx(1.0)
    assert score.mean_factor_return > 0
    assert score.mean_long_short == pytest.approx(12.0 / 10.0 - 8.0 / 10.0)
    assert report.redundant[0].left == "mom"
    assert report.redundant[0].right == "mom_copy"
    assert report.redundant[0].median_abs_corr == pytest.approx(1.0)


def test_prepare_keeps_rank_when_size_does_not_vary():
    prepared = prepare_exposures(
        {"A": 3.0, "B": 2.0, "C": 1.0},
        {"A": "tech", "B": "tech", "C": "tech"},
        {"A": 1.0, "B": 1.0, "C": 1.0},
    )
    assert prepared["A"] > prepared["B"] > prepared["C"]


def test_factor_cannot_read_the_next_bar():
    start = date(2018, 1, 1)
    data = HistoricalDailyData({"A": _bars("A", start, [10.0, 11.0, 12.0])})
    library = FactorLibrary()
    library.register(_Snooper())
    with pytest.raises(LookAheadError):
        run_factor_test(library, data, _FlatCaps(), horizons=(2,), min_names=2)


class _Probe(CrossSectionalFactor):
    def __init__(self):
        self.symbols_seen: list[str] = []
        self.saw_full_store = False
        self.future_bar = False

    @property
    def name(self) -> str:
        return "probe"

    def exposures(self, ctx: StrategyContext) -> dict[str, float]:
        self.symbols_seen = ctx.symbols()
        self.saw_full_store = hasattr(ctx.data, "_bars")
        released = getattr(ctx.data, "_released", {})
        self.future_bar = any(
            bar.day > ctx.day for bars in released.values() for bar in bars
        )
        return {symbol: 1.0 for symbol in self.symbols_seen}


def test_one_call_opens_only_the_named_sample():
    def three(symbol, start, last_open):
        return _bars(
            symbol,
            start,
            [10.0, 10.0, last_open],
            [10.0, 10.0, last_open],
        )

    bars = {}
    for symbol, last in (("A", 12.0), ("B", 10.0), ("C", 8.0)):
        bars[symbol] = three(symbol, date(2018, 1, 1), last) + three(
            symbol, date(2024, 1, 2), last
        )
    bars["LATER"] = three("LATER", date(2024, 1, 2), 12.0)
    library = FactorLibrary()
    probe = _Probe()
    library.register(probe)
    library.register(_Score("mom", {"A": 3.0, "B": 2.0, "C": 1.0, "LATER": 4.0}))
    train = run_factor_test(
        library, HistoricalDailyData(bars), _FlatCaps(), horizons=(2,), min_names=3, groups=3
    )
    assert [item.split for item in train.factors[0].splits] == ["train"]
    train_mom = next(item for item in train.factors if item.name == "mom")
    assert train_mom.splits[0].horizons[0].n == 1
    assert "LATER" not in probe.symbols_seen
    assert probe.saw_full_store is False
    assert probe.future_bar is False
    validation = run_factor_test(
        library,
        HistoricalDailyData(bars),
        _FlatCaps(),
        sample="validation",
        horizons=(2,),
        min_names=3,
        groups=3,
    )
    assert [item.split for item in validation.factors[0].splits] == ["validation"]
    assert validation.dependence == []
    mom = next(item for item in validation.factors if item.name == "mom")
    assert mom.splits[0].horizons[0].n == 1


def test_exit_that_crosses_into_validation_is_dropped():
    bars = {
        symbol: [
            Bar(date(2023, 12, 31), symbol, 10, 10.2, 9.8, 10, 1),
            Bar(date(2024, 1, 2), symbol, 10, 10.2, 9.8, 10, 1),
            Bar(date(2024, 1, 3), symbol, 11, 11.2, 10.8, 11, 1),
        ]
        for symbol in ("A", "B", "C")
    }
    library = FactorLibrary()
    library.register(_Score("mom", {"A": 3.0, "B": 2.0, "C": 1.0}))
    report = run_factor_test(
        library,
        HistoricalDailyData(bars),
        _FlatCaps(),
        horizons=(2,),
        min_names=3,
        groups=3,
    )
    assert report.factors[0].splits[0].horizons[0].n == 0
