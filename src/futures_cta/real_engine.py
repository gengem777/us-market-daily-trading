"""Per-contract CTA backtest engine: real contracts, real roll P&L.

For strategies (e.g. carry) where the roll spread matters, the continuous
series is only a signal input; positions, fills and P&L always live on
actual contracts.

Inputs:
- `PerContractData`: point-in-time bars per actual contract symbol
  (e.g. "ESH6", "ESM6"), grouped under a root (e.g. "ES").
- Active-contract schedule per root: list of (effective_date, contract)
  meaning "from this date on, new positions go to this contract". It must
  be generated with point-in-time information only (e.g. prior-day
  volume/OI) — that is the researcher's responsibility.

Daily cycle (same no-look-ahead ordering as the continuous engine):

1. ROLL  — if the active contract changed and we hold the old one, close
           the old contract at ITS open and reopen the same signed size in
           the new contract at ITS open; both legs pay slippage+commission.
           The roll spread is therefore captured with real prices.
2. TRADE — targets decided on day t-1 trade at today's open on the active
           contract.
3. MARK  — mark each held contract at its own close.
4. DECIDE — strategy sees point-in-time history, returns target contracts
            per ROOT for t+1.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import date

from .data import FuturesBar, Instrument, LookAheadError
from .engine import CTACostModel


class PerContractData:
    """Point-in-time store of bars for actual contracts, grouped by root."""

    def __init__(
        self,
        instruments: dict[str, Instrument],          # root -> spec
        contracts_by_root: dict[str, list[str]],      # root -> contract symbols
        bars_by_contract: dict[str, list[FuturesBar]],
    ):
        self.instruments = dict(instruments)
        self.root_of: dict[str, str] = {}
        for root, contracts in contracts_by_root.items():
            if root not in instruments:
                raise ValueError(f"no instrument spec for root {root}")
            for c in contracts:
                self.root_of[c] = root
        unknown = set(bars_by_contract) - set(self.root_of)
        if unknown:
            raise ValueError(f"bars for unknown contracts: {sorted(unknown)}")
        self._bars: dict[str, list[FuturesBar]] = {}
        for contract, bars in bars_by_contract.items():
            ordered = sorted(bars, key=lambda b: b.day)
            for a, b in zip(ordered, ordered[1:]):
                if a.day == b.day:
                    raise ValueError(f"duplicate bar for {contract} on {a.day}")
            self._bars[contract] = ordered
        self._current_day: date | None = None
        self._released: dict[str, int] = {c: 0 for c in self._bars}

    def trading_days(self) -> list[date]:
        days = {b.day for bars in self._bars.values() for b in bars}
        return sorted(days)

    def advance_to(self, day: date) -> None:
        if self._current_day is not None and day <= self._current_day:
            raise ValueError("advance_to must move strictly forward in time")
        self._current_day = day
        for contract, bars in self._bars.items():
            i = self._released[contract]
            while i < len(bars) and bars[i].day <= day:
                i += 1
            self._released[contract] = i

    @property
    def current_day(self) -> date | None:
        return self._current_day

    def instrument_for(self, contract: str) -> Instrument:
        return self.instruments[self.root_of[contract]]

    def bar_on(self, contract: str, day: date) -> FuturesBar | None:
        if self._current_day is None or day > self._current_day:
            raise LookAheadError(f"bar_on({contract}, {day}) beyond current day")
        for bar in self._bars.get(contract, []):
            if bar.day == day:
                return bar
        return None

    def history(self, contract: str, n: int | None = None) -> list[FuturesBar]:
        """Released bars for a contract, oldest first (point-in-time safe)."""
        end = self._released.get(contract, 0)
        bars = self._bars.get(contract, [])[:end]
        if n is not None:
            bars = bars[-n:]
        return list(bars)

    def latest(self, contract: str) -> FuturesBar | None:
        hist = self.history(contract, 1)
        return hist[0] if hist else None


class ActiveContractSchedule:
    """Per root: (effective_date, contract) entries, point-in-time generated."""

    def __init__(self, schedule: dict[str, list[tuple[date, str]]]):
        self._by_root: dict[str, tuple[list[date], list[str]]] = {}
        for root, entries in schedule.items():
            ordered = sorted(entries, key=lambda e: e[0])
            days = [d for d, _ in ordered]
            if len(set(days)) != len(days):
                raise ValueError(f"{root}: duplicate effective dates in schedule")
            self._by_root[root] = (days, [c for _, c in ordered])

    def roots(self) -> list[str]:
        return sorted(self._by_root)

    def active_on(self, root: str, day: date) -> str | None:
        days, contracts = self._by_root.get(root, ([], []))
        i = bisect_right(days, day)
        return contracts[i - 1] if i > 0 else None


@dataclass(frozen=True)
class ContractTrade:
    day: date
    contract: str
    contracts_delta: float
    fill_price: float
    cost: float
    is_roll: bool = False


@dataclass
class RealCTABacktestResult:
    nav_curve: list[tuple[date, float]] = field(default_factory=list)
    trades: list[ContractTrade] = field(default_factory=list)
    target_log: list[tuple[date, dict[str, float]]] = field(default_factory=list)

    @property
    def final_nav(self) -> float:
        return self.nav_curve[-1][1] if self.nav_curve else 0.0


@dataclass(frozen=True)
class RealCTAContext:
    """Point-in-time view for per-contract strategies.

    `positions` is per ROOT (signed contracts on the currently held contract).
    Use `data.history(contract)` for per-contract curves (e.g. carry needs
    front and next contracts) and any continuous series you prepared as a
    signal input via your own strategy state — decisions remain per root.
    """

    day: date
    data: PerContractData
    schedule: ActiveContractSchedule
    nav: float
    positions: dict[str, float]  # root -> signed contracts

    def active_contract(self, root: str) -> str | None:
        return self.schedule.active_on(root, self.day)


class RealCTAStrategy:
    """Implement `target_positions(ctx) -> {root: signed contracts}`."""

    def target_positions(self, ctx: RealCTAContext) -> dict[str, float]:
        raise NotImplementedError


class RealContractCTAEngine:
    def __init__(
        self,
        data: PerContractData,
        schedule: ActiveContractSchedule,
        strategy: RealCTAStrategy,
        initial_nav: float = 1_000_000.0,
        cost_model: CTACostModel | None = None,
    ):
        self.data = data
        self.schedule = schedule
        self.strategy = strategy
        self.nav = initial_nav
        self.cost_model = cost_model or CTACostModel()
        # root -> (contract symbol, signed contracts)
        self.positions: dict[str, tuple[str, float]] = {}
        self.mark_prices: dict[str, float] = {}  # contract -> last mark price

    def run(self) -> RealCTABacktestResult:
        result = RealCTABacktestResult()
        pending_targets: dict[str, float] | None = None
        pending_decision_day: date | None = None

        for day in self.data.trading_days():
            self.data.advance_to(day)

            # 1. ROLL held positions whose active contract changed.
            self._roll_positions(day, result)

            # 2. TRADE yesterday's targets at today's open (active contract).
            if pending_targets is not None:
                if pending_decision_day is not None and pending_decision_day >= day:
                    raise ValueError("targets decided today cannot trade today: look-ahead")
                self._trade_to_targets(pending_targets, day, result)
                pending_targets = None

            # 3. MARK each held contract at its own close.
            for root, (contract, qty) in list(self.positions.items()):
                bar = self.data.bar_on(contract, day)
                if bar is None:
                    continue
                prev = self.mark_prices.get(contract, bar.close)
                pv = self.data.instrument_for(contract).point_value
                self.nav += qty * (bar.close - prev) * pv
                self.mark_prices[contract] = bar.close
            result.nav_curve.append((day, self.nav))

            # 4. DECIDE for t+1.
            ctx = RealCTAContext(
                day=day,
                data=self.data,
                schedule=self.schedule,
                nav=self.nav,
                positions={r: q for r, (_, q) in self.positions.items()},
            )
            targets = self.strategy.target_positions(ctx) or {}
            result.target_log.append((day, dict(targets)))
            pending_targets = {r: float(q) for r, q in targets.items()}
            pending_decision_day = day

        return result

    # ---- internals ----------------------------------------------------------

    def _fill(self, contract: str, delta: float, day: date, is_roll: bool,
              result: RealCTABacktestResult) -> bool:
        """Trade `delta` contracts of `contract` at today's open. True if filled."""
        bar = self.data.bar_on(contract, day)
        if bar is None:
            return False
        inst = self.data.instrument_for(contract)
        slip = self.cost_model.slippage_ticks * inst.tick_size
        fill_px = bar.open + slip if delta > 0 else bar.open - slip
        prev_mark = self.mark_prices.get(contract, fill_px)
        self.nav += delta * (prev_mark - fill_px) * inst.point_value
        cost = abs(delta) * self.cost_model.commission_per_contract
        self.nav -= cost
        self.mark_prices.setdefault(contract, prev_mark)
        result.trades.append(ContractTrade(
            day=day, contract=contract, contracts_delta=delta,
            fill_price=fill_px, cost=cost, is_roll=is_roll,
        ))
        return True

    def _roll_positions(self, day: date, result: RealCTABacktestResult) -> None:
        for root, (held_contract, qty) in list(self.positions.items()):
            active = self.schedule.active_on(root, day)
            if active is None or active == held_contract or abs(qty) < 1e-9:
                continue
            # Close old leg, open new leg, both at real opens.
            if not self._fill(held_contract, -qty, day, True, result):
                continue  # old contract not trading today; try next day
            self.mark_prices.pop(held_contract, None)
            if self._fill(active, qty, day, True, result):
                self.positions[root] = (active, qty)
            else:
                # New contract not trading today: flat until it trades.
                self.positions.pop(root, None)

    def _trade_to_targets(self, targets: dict[str, float], day: date,
                          result: RealCTABacktestResult) -> None:
        roots = set(self.positions) | set(targets)
        for root in sorted(roots):
            target = targets.get(root, 0.0)
            held_contract, current = self.positions.get(root, (None, 0.0))
            active = self.schedule.active_on(root, day)
            if active is None:
                continue
            if held_contract is not None and held_contract != active:
                # Roll pending (old contract had no bar today); do not mix
                # exposure across two contracts — wait for the roll.
                continue
            delta = target - current
            if abs(delta) < 1e-9:
                continue
            if not self._fill(active, delta, day, False, result):
                continue
            new_qty = current + delta
            if abs(new_qty) < 1e-9:
                self.positions.pop(root, None)
                self.mark_prices.pop(active, None)
            else:
                self.positions[root] = (active, new_qty)
