"""Point-in-time futures data store for futures_cta.

Same look-ahead firewall principle as equity_lf but independent code:
strategies reach history only through `ContinuousFuturesData.history()`,
which never returns a bar newer than the current simulation day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Instrument:
    symbol: str                 # e.g. "ES", "CL", "GC"
    point_value: float          # dollar value of a 1.0 price move per contract
    tick_size: float = 0.01
    margin_per_contract: float = 0.0  # informational; engine tracks NAV, not margin calls

    def __post_init__(self) -> None:
        if self.point_value <= 0:
            raise ValueError(f"{self.symbol}: point_value must be positive")
        if self.tick_size <= 0:
            raise ValueError(f"{self.symbol}: tick_size must be positive")


@dataclass(frozen=True)
class FuturesBar:
    day: date
    symbol: str
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0
    open_interest: float = 0.0

    def __post_init__(self) -> None:
        if not (self.low <= self.open <= self.high):
            raise ValueError(f"{self.symbol} {self.day}: open outside [low, high]")
        if not (self.low <= self.close <= self.high):
            raise ValueError(f"{self.symbol} {self.day}: close outside [low, high]")


class LookAheadError(RuntimeError):
    """Raised when something asks for data beyond the current simulation day."""


class ContinuousFuturesData:
    """Back-adjusted continuous series per instrument, point-in-time access.

    Note for researchers: back-adjusted series must be built with roll dates
    and adjustments known at the time (no future roll information); this
    class assumes the input series already satisfies that.
    """

    def __init__(self, instruments: dict[str, Instrument], bars_by_symbol: dict[str, list[FuturesBar]]):
        unknown = set(bars_by_symbol) - set(instruments)
        if unknown:
            raise ValueError(f"bars given for unknown instruments: {sorted(unknown)}")
        self.instruments = dict(instruments)
        self._bars: dict[str, list[FuturesBar]] = {}
        for symbol, bars in bars_by_symbol.items():
            ordered = sorted(bars, key=lambda b: b.day)
            for a, b in zip(ordered, ordered[1:]):
                if a.day == b.day:
                    raise ValueError(f"duplicate bar for {symbol} on {a.day}")
            self._bars[symbol] = ordered
        self._current_day: date | None = None
        self._released: dict[str, int] = {s: 0 for s in self._bars}

    # ---- engine-facing API -------------------------------------------------

    def trading_days(self) -> list[date]:
        days = {b.day for bars in self._bars.values() for b in bars}
        return sorted(days)

    def advance_to(self, day: date) -> None:
        if self._current_day is not None and day <= self._current_day:
            raise ValueError("advance_to must move strictly forward in time")
        self._current_day = day
        for symbol, bars in self._bars.items():
            i = self._released[symbol]
            while i < len(bars) and bars[i].day <= day:
                i += 1
            self._released[symbol] = i

    def bar_on(self, symbol: str, day: date) -> FuturesBar | None:
        if self._current_day is None or day > self._current_day:
            raise LookAheadError(f"bar_on({symbol}, {day}) beyond current day")
        for bar in self._bars.get(symbol, []):
            if bar.day == day:
                return bar
        return None

    # ---- strategy-facing API ----------------------------------------------

    @property
    def current_day(self) -> date | None:
        return self._current_day

    def symbols(self) -> list[str]:
        return sorted(self._bars)

    def instrument(self, symbol: str) -> Instrument:
        return self.instruments[symbol]

    def history(self, symbol: str, n: int | None = None) -> list[FuturesBar]:
        """Released bars for `symbol`, oldest first; last `n` if given."""
        end = self._released.get(symbol, 0)
        bars = self._bars.get(symbol, [])[:end]
        if n is not None:
            bars = bars[-n:]
        return list(bars)

    def latest(self, symbol: str) -> FuturesBar | None:
        hist = self.history(symbol, 1)
        return hist[0] if hist else None
