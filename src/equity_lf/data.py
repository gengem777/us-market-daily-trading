"""Point-in-time daily bar store for equity_lf.

The data handler is the look-ahead firewall: strategies can only reach
history through `HistoricalDailyData.history()`, which never returns a bar
newer than the engine's current simulation day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Bar:
    day: date
    symbol: str
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0

    def __post_init__(self) -> None:
        if not (self.low <= self.open <= self.high):
            raise ValueError(f"{self.symbol} {self.day}: open outside [low, high]")
        if not (self.low <= self.close <= self.high):
            raise ValueError(f"{self.symbol} {self.day}: close outside [low, high]")


class HistoricalDailyData:
    """Holds full bar history but only exposes bars up to the current day."""

    def __init__(self, bars_by_symbol: dict[str, list[Bar]]):
        self._bars: dict[str, list[Bar]] = {}
        for symbol, bars in bars_by_symbol.items():
            ordered = sorted(bars, key=lambda b: b.day)
            for a, b in zip(ordered, ordered[1:]):
                if a.day == b.day:
                    raise ValueError(f"duplicate bar for {symbol} on {a.day}")
            self._bars[symbol] = ordered
        self._current_day: date | None = None
        # per-symbol index of the last *released* bar (exclusive end)
        self._released: dict[str, int] = {s: 0 for s in self._bars}

    # ---- engine-facing API -------------------------------------------------

    def trading_days(self) -> list[date]:
        days = {b.day for bars in self._bars.values() for b in bars}
        return sorted(days)

    def advance_to(self, day: date) -> None:
        """Release all bars dated <= day. Must be called with increasing days."""
        if self._current_day is not None and day <= self._current_day:
            raise ValueError("advance_to must move strictly forward in time")
        self._current_day = day
        for symbol, bars in self._bars.items():
            i = self._released[symbol]
            while i < len(bars) and bars[i].day <= day:
                i += 1
            self._released[symbol] = i

    def bar_on(self, symbol: str, day: date) -> Bar | None:
        """Engine/execution access to a specific day's bar (e.g. today's open).

        Only bars up to the current simulation day are reachable.
        """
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

    def history(self, symbol: str, n: int | None = None) -> list[Bar]:
        """Released bars for `symbol`, oldest first; last `n` if given.

        Guaranteed to contain no bar newer than the current simulation day.
        """
        end = self._released.get(symbol, 0)
        bars = self._bars.get(symbol, [])[:end]
        if n is not None:
            bars = bars[-n:]
        return list(bars)

    def latest(self, symbol: str) -> Bar | None:
        hist = self.history(symbol, 1)
        return hist[0] if hist else None


class LookAheadError(RuntimeError):
    """Raised when something asks for data beyond the current simulation day."""
