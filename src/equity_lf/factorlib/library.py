"""Register equity factors and score them the way the desk froze the test.

Processing, in order, on each cross-section: median-MAD winsorize, neutralize
industry and log float cap, then standardize. Rank IC is Spearman. The factor
return is a weighted least-squares slope with weight sqrt(float cap). The
long-short is the equal-weight top group minus the bottom group.

Sample, with no shared dates:

- train: 2018-01-01 through 2023-12-31
- validation: 2024-01-01 through 2025-12-31
- test: 2026-01-01 through 2026-12-08

A forward return that leaves its decision's sample is dropped. Independence
uses only the training sample, and it was fixed before any stock Rank IC:
two factors are redundant when the median absolute same-day correlation of
their processed exposures is above 0.70. The kept factor is the one that was
registered first, not the one with the higher training IC.

The return is the next session's open to the open ``horizon`` sessions later.
Default horizons are 5, 10, and 20. None of them is used to pick a winner.

One call scores one sample. The default is train. Validation and test are
separate calls, opened only when the caller asks for that sample by name.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date

from ..data import Bar, HistoricalDailyData, LookAheadError
from ..strategy import StrategyContext
from .stats import median, ols_residuals, pearson, spearman, winsorize_mad, wls_slope, zscore

TRAIN_START = date(2018, 1, 1)
VALIDATION_START = date(2024, 1, 1)
TEST_START = date(2026, 1, 1)
TEST_END = date(2026, 12, 8)
DEPENDENCE_THRESHOLD = 0.70
DEFAULT_HORIZONS = (5, 10, 20)
SAMPLES = ("train", "validation", "test")


class ReleasedDailyData:
    """Bars known at the close of one day. Later bars are not stored here."""

    def __init__(self, released: dict[str, list[Bar]], current_day: date):
        self._released = {
            symbol: [bar for bar in bars if bar.day <= current_day]
            for symbol, bars in released.items()
            if any(bar.day <= current_day for bar in bars)
        }
        self._current_day = current_day

    @property
    def current_day(self) -> date:
        return self._current_day

    def history(self, symbol: str, n: int | None = None) -> list[Bar]:
        bars = self._released.get(symbol, [])
        if n is not None:
            bars = bars[-n:]
        return list(bars)

    def latest(self, symbol: str) -> Bar | None:
        hist = self.history(symbol, 1)
        return hist[0] if hist else None

    def symbols(self) -> list[str]:
        """Names with a bar on the current day, not every name in the file."""
        return sorted(
            symbol
            for symbol, bars in self._released.items()
            if bars and bars[-1].day == self._current_day
        )

    def bar_on(self, symbol: str, day: date) -> Bar | None:
        if day > self._current_day:
            raise LookAheadError(f"bar_on({symbol}, {day}) beyond current day")
        for bar in self._released.get(symbol, []):
            if bar.day == day:
                return bar
        return None


def _view_for_day(data: HistoricalDailyData, day: date) -> ReleasedDailyData:
    return ReleasedDailyData(
        {symbol: list(bars) for symbol, bars in data._bars.items()}, day
    )


def sample_of(day: date) -> str | None:
    if day < TRAIN_START or day > TEST_END:
        return None
    if day < VALIDATION_START:
        return "train"
    if day < TEST_START:
        return "validation"
    return "test"


class CrossSectionalFactor(ABC):
    """One named cross-sectional exposure, known at the close of ``ctx.day``."""

    @property
    @abstractmethod
    def name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def exposures(self, ctx: StrategyContext) -> dict[str, float]:
        """Map symbol to a finite exposure. Omit names with no value that day."""
        raise NotImplementedError


@dataclass(frozen=True)
class DescriptorView:
    industry: dict[str, str]
    log_float_cap: dict[str, float]
    float_cap: dict[str, float]


class Descriptors(ABC):
    """Point-in-time industry and float cap. Same firewall as a factor."""

    @abstractmethod
    def on(self, ctx: StrategyContext) -> DescriptorView:
        raise NotImplementedError


class FactorLibrary:
    def __init__(self) -> None:
        self._factors: dict[str, CrossSectionalFactor] = {}

    def register(self, factor: CrossSectionalFactor) -> None:
        if not factor.name or factor.name in self._factors:
            raise ValueError(f"factor name already registered or empty: {factor.name!r}")
        self._factors[factor.name] = factor

    def names(self) -> list[str]:
        return list(self._factors)

    def get(self, name: str) -> CrossSectionalFactor:
        return self._factors[name]


def rank_ic(exposures: dict[str, float], forward_returns: dict[str, float]) -> float | None:
    """Spearman rank correlation on the names present in both maps."""
    keys = sorted(set(exposures) & set(forward_returns))
    if len(keys) < 2:
        return None
    return spearman([exposures[k] for k in keys], [forward_returns[k] for k in keys])


def neutralize(
    exposures: dict[str, float], controls: dict[str, dict[str, float]]
) -> dict[str, float]:
    """Residual of the exposure on an intercept and the control exposures.

    A control with no cross-sectional variation is ignored. Collinear
    controls raise ``ValueError``.
    """
    if not exposures:
        return {}
    usable = {
        name: values
        for name, values in controls.items()
        if values and max(values.values()) - min(values.values()) > 0
    }
    if not usable:
        return dict(exposures)
    names = set(exposures)
    for values in usable.values():
        names &= set(values)
    symbols = sorted(names)
    if len(symbols) < 2:
        return {}
    control_names = sorted(usable)
    y = [exposures[s] for s in symbols]
    rows = [[usable[c][s] for c in control_names] for s in symbols]
    resid = ols_residuals(y, rows)
    return {symbol: resid[i] for i, symbol in enumerate(symbols)}


def prepare_exposures(
    raw: dict[str, float],
    industry: dict[str, str],
    log_float_cap: dict[str, float],
    *,
    n_mad: float = 5.0,
) -> dict[str, float]:
    """Winsorize, neutralize industry and log float cap, then standardize."""
    names = sorted(set(raw) & set(industry) & set(log_float_cap))
    if len(names) < 2:
        return {}
    clipped = winsorize_mad({name: raw[name] for name in names}, n_mad)
    controls = _industry_dummies({name: industry[name] for name in names})
    controls["log_float_cap"] = {name: log_float_cap[name] for name in names}
    return zscore(neutralize(clipped, controls))


def _industry_dummies(industry: dict[str, str]) -> dict[str, dict[str, float]]:
    levels = sorted(set(industry.values()))
    if len(levels) <= 1:
        return {}
    # Drop one level so the dummies are not collinear with the intercept.
    return {
        f"industry:{level}": {
            symbol: 1.0 if industry[symbol] == level else 0.0 for symbol in industry
        }
        for level in levels[:-1]
    }


@dataclass
class ICSummary:
    n: int
    mean: float
    std: float
    ir: float
    tstat: float
    positive_frac: float


@dataclass
class HorizonScore:
    horizon: int
    n: int
    ic: ICSummary | None = None
    mean_factor_return: float | None = None
    factor_return_tstat: float | None = None
    mean_long_short: float | None = None


@dataclass
class SplitScore:
    split: str
    horizons: list[HorizonScore] = field(default_factory=list)


@dataclass
class FactorScore:
    name: str
    splits: list[SplitScore] = field(default_factory=list)


@dataclass(frozen=True)
class Dependence:
    left: str
    right: str
    median_abs_corr: float
    n_days: int


@dataclass
class FactorTestReport:
    factors: list[FactorScore]
    dependence: list[Dependence]
    redundant: list[Dependence]


def _finite(raw: dict[str, float], label: str) -> dict[str, float]:
    out: dict[str, float] = {}
    for symbol, value in raw.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{label} {symbol}: value must be a real number")
        number = float(value)
        if number != number or number in (float("inf"), float("-inf")):
            raise ValueError(f"{label} {symbol}: value must be finite")
        out[symbol] = number
    return out


def _summarize(ics: list[float]) -> ICSummary | None:
    n = len(ics)
    if n == 0:
        return None
    mean = sum(ics) / n
    var = sum((x - mean) ** 2 for x in ics) / (n - 1) if n > 1 else 0.0
    std = var ** 0.5
    ir = mean / std if std > 0 else 0.0
    tstat = ir * (n ** 0.5) if std > 0 else 0.0
    return ICSummary(
        n=n,
        mean=mean,
        std=std,
        ir=ir,
        tstat=tstat,
        positive_frac=sum(1 for x in ics if x > 0) / n,
    )


def _mean_tstat(values: list[float]) -> tuple[float | None, float | None]:
    n = len(values)
    if n == 0:
        return None, None
    mean = sum(values) / n
    if n == 1:
        return mean, None
    std = (sum((value - mean) ** 2 for value in values) / (n - 1)) ** 0.5
    if std == 0:
        return mean, None
    return mean, mean / std * (n ** 0.5)


def _forward_open_return(
    bars: list[Bar], decision_day: date, horizon: int, split: str
) -> float | None:
    if horizon < 2:
        raise ValueError("horizon must be at least 2 sessions so entry and exit differ")
    index = {bar.day: i for i, bar in enumerate(bars)}
    i = index.get(decision_day)
    if i is None or i + horizon >= len(bars):
        return None
    entry = bars[i + 1].open
    exit_bar = bars[i + horizon]
    if sample_of(exit_bar.day) != split or entry <= 0 or exit_bar.open <= 0:
        return None
    return exit_bar.open / entry - 1.0


def _long_short(
    exposures: dict[str, float],
    forwards: dict[str, float],
    groups: int,
) -> float | None:
    keys = sorted(set(exposures) & set(forwards))
    if len(keys) < groups:
        return None
    width = len(keys) // groups
    if width < 1:
        return None
    ranked = sorted(keys, key=lambda symbol: (exposures[symbol], symbol))
    short = ranked[:width]
    long = ranked[-width:]
    return (
        sum(forwards[s] for s in long) / width
        - sum(forwards[s] for s in short) / width
    )


def run_factor_test(
    library: FactorLibrary,
    data: HistoricalDailyData,
    descriptors: Descriptors,
    *,
    sample: str = "train",
    horizons: tuple[int, ...] = DEFAULT_HORIZONS,
    min_names: int = 30,
    groups: int = 5,
    n_mad: float = 5.0,
    dependence_threshold: float = DEPENDENCE_THRESHOLD,
) -> FactorTestReport:
    """Score every registered factor on one sample.

    ``sample`` is ``train`` by default. ``validation`` and ``test`` are
    separate calls. Pass a fresh ``HistoricalDailyData``. Independence is
    computed only on a training call. Factors receive bars released through
    that close, not the store that still holds later bars.
    """
    if sample not in SAMPLES:
        raise ValueError(f"sample must be one of {SAMPLES}")
    if min_names < 2:
        raise ValueError("min_names must be at least 2")
    if groups < 2:
        raise ValueError("groups must be at least 2")
    names = library.names()
    bucket: dict[tuple[str, str, int], dict[str, list[float]]] = {}
    pair_corrs: dict[tuple[str, str], list[float]] = {}

    for day in data.trading_days():
        if sample_of(day) != sample:
            continue
        data.advance_to(day)
        ctx = StrategyContext(
            day=day, data=_view_for_day(data, day), equity=1.0, positions={}
        )
        view = descriptors.on(ctx)
        industry = view.industry
        log_cap = _finite(view.log_float_cap, "log float cap")
        float_cap = _finite(view.float_cap, "float cap")
        prepared: dict[str, dict[str, float]] = {}
        for name in names:
            raw = _finite(library.get(name).exposures(ctx), name)
            prepared[name] = prepare_exposures(raw, industry, log_cap, n_mad=n_mad)
        if sample == "train" and len(names) >= 2:
            _collect_dependence(prepared, min_names, pair_corrs)
        split = sample
        for horizon in horizons:
            forwards: dict[str, float] = {}
            for symbol, bars in data._bars.items():
                ret = _forward_open_return(bars, day, horizon, split)
                if ret is not None:
                    forwards[symbol] = ret
            for name in names:
                _collect_day(
                    bucket,
                    name,
                    split,
                    horizon,
                    prepared[name],
                    forwards,
                    float_cap,
                    min_names,
                    groups,
                )

    dependence = _dependence_table(pair_corrs)
    redundant = [item for item in dependence if item.median_abs_corr > dependence_threshold]
    factors = [
        FactorScore(name=name, splits=_split_scores(name, sample, horizons, bucket))
        for name in names
    ]
    return FactorTestReport(factors=factors, dependence=dependence, redundant=redundant)


def _collect_dependence(
    prepared: dict[str, dict[str, float]],
    min_names: int,
    pair_corrs: dict[tuple[str, str], list[float]],
) -> None:
    names = list(prepared)
    for i, left in enumerate(names):
        for right in names[i + 1 :]:
            keys = sorted(set(prepared[left]) & set(prepared[right]))
            if len(keys) < min_names:
                continue
            corr = pearson(
                [prepared[left][k] for k in keys],
                [prepared[right][k] for k in keys],
            )
            if corr is not None:
                pair_corrs.setdefault((left, right), []).append(abs(corr))


def _collect_day(
    bucket: dict[tuple[str, str, int], dict[str, list[float]]],
    name: str,
    split: str,
    horizon: int,
    exposures: dict[str, float],
    forwards: dict[str, float],
    float_cap: dict[str, float],
    min_names: int,
    groups: int,
) -> None:
    keys = sorted(set(exposures) & set(forwards) & set(float_cap))
    if len(keys) < min_names:
        return
    ic = rank_ic({k: exposures[k] for k in keys}, {k: forwards[k] for k in keys})
    fitted = wls_slope(
        [forwards[k] for k in keys],
        [exposures[k] for k in keys],
        [float_cap[k] ** 0.5 for k in keys],
    )
    spread = _long_short(
        {k: exposures[k] for k in keys}, {k: forwards[k] for k in keys}, groups
    )
    slot = bucket.setdefault(
        (name, split, horizon), {"ic": [], "slope": [], "spread": []}
    )
    if ic is not None:
        slot["ic"].append(ic)
    if fitted is not None:
        slot["slope"].append(fitted[0])
    if spread is not None:
        slot["spread"].append(spread)


def _dependence_table(pair_corrs: dict[tuple[str, str], list[float]]) -> list[Dependence]:
    rows = [
        Dependence(left, right, median(values), len(values))
        for (left, right), values in pair_corrs.items()
    ]
    rows.sort(key=lambda item: (-item.median_abs_corr, item.left, item.right))
    return rows


def _split_scores(
    name: str,
    split: str,
    horizons: tuple[int, ...],
    bucket: dict[tuple[str, str, int], dict[str, list[float]]],
) -> list[SplitScore]:
    horizons_out: list[HorizonScore] = []
    for horizon in horizons:
        slot = bucket.get((name, split, horizon), {"ic": [], "slope": [], "spread": []})
        mean_return, return_t = _mean_tstat(slot["slope"])
        mean_spread, _ = _mean_tstat(slot["spread"])
        horizons_out.append(
            HorizonScore(
                horizon=horizon,
                n=len(slot["ic"]),
                ic=_summarize(slot["ic"]),
                mean_factor_return=mean_return,
                factor_return_tstat=return_t,
                mean_long_short=mean_spread,
            )
        )
    return [SplitScore(split=split, horizons=horizons_out)]
