"""Event loop for futures_cta.

Daily cycle for each trading day t (strict order; this ordering is what
makes look-ahead impossible by construction):

1. TRADE — position changes decided on day t-1 execute at today's open;
           trading costs (slippage in ticks + commission per contract)
           are charged to NAV. If today is a roll date for an instrument
           (per the roll calendar), a round-trip cost (close old contract,
           open new one) is charged per contract still held after trading;
           the price gap itself is assumed handled by the back-adjusted
           continuous series.
2. RELEASE — data handler releases today's bars.
3. MARK  — mark-to-market at today's close:
           NAV += contracts x (close - prev mark price) x point_value.
4. DECIDE — strategy sees history up to and including t, returns target
            contract positions for t+1's open.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .data import ContinuousFuturesData


@dataclass(frozen=True)
class CTATrade:
    day: date
    symbol: str
    contracts_delta: float
    fill_price: float
    cost: float


@dataclass(frozen=True)
class CTACostModel:
    slippage_ticks: float = 1.0        # adverse ticks per side
    commission_per_contract: float = 2.0


@dataclass(frozen=True)
class RollCharge:
    day: date
    symbol: str
    contracts: float
    cost: float


@dataclass
class CTABacktestResult:
    nav_curve: list[tuple[date, float]] = field(default_factory=list)
    trades: list[CTATrade] = field(default_factory=list)
    target_log: list[tuple[date, dict[str, float]]] = field(default_factory=list)
    roll_charges: list[RollCharge] = field(default_factory=list)

    @property
    def final_nav(self) -> float:
        return self.nav_curve[-1][1] if self.nav_curve else 0.0


class CTABacktestEngine:
    def __init__(
        self,
        data: ContinuousFuturesData,
        strategy,
        initial_nav: float = 1_000_000.0,
        cost_model: CTACostModel | None = None,
        roll_calendar: dict[str, set[date]] | None = None,
    ):
        from .strategy import CTAStrategy  # local import avoids cycle in type check

        if not isinstance(strategy, CTAStrategy):
            raise TypeError("strategy must subclass CTAStrategy")
        self.data = data
        self.strategy = strategy
        self.nav = initial_nav
        self.cost_model = cost_model or CTACostModel()
        self.positions: dict[str, float] = {}   # symbol -> signed contracts
        self.mark_prices: dict[str, float] = {}  # symbol -> last mark price
        self.roll_calendar: dict[str, set[date]] = {
            s: set(days) for s, days in (roll_calendar or {}).items()
        }
        for symbol in self.roll_calendar:
            data.instrument(symbol)  # raises KeyError for unknown symbol

    def run(self) -> CTABacktestResult:
        from .strategy import CTAContext

        result = CTABacktestResult()
        pending_targets: dict[str, float] | None = None
        pending_decision_day: date | None = None

        for day in self.data.trading_days():
            self.data.advance_to(day)

            # 1. TRADE to yesterday's targets at today's open.
            if pending_targets is not None:
                if pending_decision_day is not None and pending_decision_day >= day:
                    raise ValueError("targets decided today cannot trade today: look-ahead")
                self._trade_to_targets(pending_targets, day, result)
                pending_targets = None

            # 1b. ROLL — charge round-trip costs on contracts held across a roll.
            self._apply_roll_charges(day, result)

            # 2./3. MARK at today's close.
            for symbol in list(self.positions):
                bar = self.data.bar_on(symbol, day)
                if bar is None:
                    continue  # instrument not trading today; mark carries over
                prev = self.mark_prices.get(symbol, bar.close)
                pv = self.data.instrument(symbol).point_value
                self.nav += self.positions[symbol] * (bar.close - prev) * pv
                self.mark_prices[symbol] = bar.close
            result.nav_curve.append((day, self.nav))

            # 4. DECIDE at the close.
            ctx = CTAContext(
                day=day,
                data=self.data,
                nav=self.nav,
                positions=dict(self.positions),
            )
            targets = self.strategy.target_positions(ctx) or {}
            for symbol in targets:
                self.data.instrument(symbol)  # raises KeyError for unknown symbol
            result.target_log.append((day, dict(targets)))
            pending_targets = {s: float(c) for s, c in targets.items()}
            pending_decision_day = day

        return result

    def _apply_roll_charges(self, day: date, result: CTABacktestResult) -> None:
        for symbol, contracts in list(self.positions.items()):
            if day not in self.roll_calendar.get(symbol, ()):
                continue
            inst = self.data.instrument(symbol)
            per_contract = 2.0 * (
                self.cost_model.slippage_ticks * inst.tick_size * inst.point_value
                + self.cost_model.commission_per_contract
            )
            cost = abs(contracts) * per_contract
            if cost <= 0:
                continue
            self.nav -= cost
            result.roll_charges.append(
                RollCharge(day=day, symbol=symbol, contracts=contracts, cost=cost)
            )

    def _trade_to_targets(
        self, targets: dict[str, float], day: date, result: CTABacktestResult
    ) -> None:
        for symbol in sorted(set(self.positions) | set(targets)):
            target = targets.get(symbol, 0.0)
            current = self.positions.get(symbol, 0.0)
            delta = target - current
            if abs(delta) < 1e-9:
                continue
            bar = self.data.bar_on(symbol, day)
            if bar is None:
                continue  # cannot trade today; target stays unfilled (realistic)
            inst = self.data.instrument(symbol)
            slip = self.cost_model.slippage_ticks * inst.tick_size
            fill_px = bar.open + slip if delta > 0 else bar.open - slip
            # Entering/changing a position: realize slippage vs open as cost via
            # marking the new contracts from fill price.
            prev_mark = self.mark_prices.get(symbol, fill_px)
            # PnL on existing contracts from previous mark to fill moment is
            # captured at the close mark step; here we only account the new
            # contracts' basis: adjust NAV for the difference between fill and
            # the mark price that the close-mark step will assume.
            self.nav += delta * (prev_mark - fill_px) * inst.point_value
            cost = abs(delta) * self.cost_model.commission_per_contract
            self.nav -= cost
            new_pos = current + delta
            if abs(new_pos) < 1e-9:
                self.positions.pop(symbol, None)
                self.mark_prices.pop(symbol, None)
            else:
                self.positions[symbol] = new_pos
                self.mark_prices.setdefault(symbol, prev_mark)
            result.trades.append(
                CTATrade(day=day, symbol=symbol, contracts_delta=delta, fill_price=fill_px, cost=cost)
            )
