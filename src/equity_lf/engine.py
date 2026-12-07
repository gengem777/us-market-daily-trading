"""Event loop for equity_lf.

Daily cycle for each trading day t (strict order, which is what makes
look-ahead impossible by construction):

1. FILL   — orders queued on day t-1 execute at today's open.
2. RELEASE — data handler releases today's bars (advance_to(t)).
3. MARK   — portfolio is marked at today's close -> equity curve point.
4. DECIDE — strategy sees history up to and including t, emits target
            weights; they become orders for t+1's open.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .data import HistoricalDailyData
from .events import FillEvent, OrderEvent, SignalEvent
from .execution import CostModel, NextOpenExecutionHandler
from .portfolio import EquityPortfolio
from .strategy import EquityStrategy, StrategyContext


@dataclass
class BacktestResult:
    equity_curve: list[tuple[date, float]] = field(default_factory=list)
    fills: list[FillEvent] = field(default_factory=list)
    signals: list[SignalEvent] = field(default_factory=list)

    @property
    def final_equity(self) -> float:
        return self.equity_curve[-1][1] if self.equity_curve else 0.0


class EquityBacktestEngine:
    def __init__(
        self,
        data: HistoricalDailyData,
        strategy: EquityStrategy,
        initial_cash: float = 1_000_000.0,
        cost_model: CostModel | None = None,
    ):
        self.data = data
        self.strategy = strategy
        self.portfolio = EquityPortfolio(cash=initial_cash)
        self.execution = NextOpenExecutionHandler(cost_model)

    def run(self) -> BacktestResult:
        result = BacktestResult()
        pending_orders: list[OrderEvent] = []

        for day in self.data.trading_days():
            # 1. FILL yesterday's orders at today's open.
            #    advance_to(day) first so today's open is reachable; execution
            #    only reads opens, and the strategy has not run for `day` yet.
            self.data.advance_to(day)
            fills = self.execution.execute(
                pending_orders, day, self.data, self.portfolio
            )
            result.fills.extend(fills)
            pending_orders = []

            # 2./3. MARK portfolio at today's close.
            equity = self.portfolio.market_value(self.data, day)
            result.equity_curve.append((day, equity))

            # 4. DECIDE at the close; orders fill at the next session's open.
            ctx = StrategyContext(
                day=day,
                data=self.data,
                equity=equity,
                positions=dict(self.portfolio.positions),
            )
            weights = self.strategy.target_weights(ctx) or {}
            self._validate_weights(weights)
            result.signals.append(SignalEvent(decision_day=day, target_weights=dict(weights)))

            current = set(self.portfolio.positions)
            targets = set(weights)
            for symbol in sorted(current | targets):
                pending_orders.append(
                    OrderEvent(
                        decision_day=day,
                        symbol=symbol,
                        target_weight=float(weights.get(symbol, 0.0)),
                    )
                )

        return result

    @staticmethod
    def _validate_weights(weights: dict[str, float]) -> None:
        gross = sum(abs(w) for w in weights.values())
        if gross > 2.0 + 1e-9:
            raise ValueError(f"gross exposure {gross:.2f} > 2.0; cap leverage in the strategy")
