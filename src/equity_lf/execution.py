"""Simulated execution for equity_lf: next-open fills with cost model."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .data import HistoricalDailyData
from .events import FillEvent, OrderEvent
from .portfolio import EquityPortfolio


@dataclass(frozen=True)
class CostModel:
    commission_bps: float = 1.0  # per-notional commission, basis points
    slippage_bps: float = 2.0    # adverse price impact, basis points


class NextOpenExecutionHandler:
    """Fills orders decided at close t at the open of the fill day (t+1).

    Rebalance math uses the fill-day open and the portfolio equity marked
    with information available at that moment; it never reads the fill
    day's close.
    """

    def __init__(self, cost_model: CostModel | None = None):
        self.cost_model = cost_model or CostModel()

    def execute(
        self,
        orders: list[OrderEvent],
        fill_day: date,
        data: HistoricalDailyData,
        portfolio: EquityPortfolio,
    ) -> list[FillEvent]:
        if not orders:
            return []

        # Equity for sizing: cash + positions marked at fill-day OPEN.
        equity = portfolio.cash
        opens: dict[str, float] = {}
        for symbol in set(list(portfolio.positions) + [o.symbol for o in orders]):
            bar = data.bar_on(symbol, fill_day)
            if bar is not None:
                opens[symbol] = bar.open
        for symbol, shares in portfolio.positions.items():
            if symbol in opens:
                equity += shares * opens[symbol]
            else:
                last = data.latest(symbol)
                if last is None:
                    raise ValueError(f"cannot mark {symbol} on {fill_day}")
                equity += shares * last.close

        fills: list[FillEvent] = []
        for order in orders:
            if order.decision_day >= fill_day:
                raise ValueError(
                    f"order decided {order.decision_day} cannot fill same day "
                    f"or earlier ({fill_day}): look-ahead"
                )
            open_px = opens.get(order.symbol)
            if open_px is None:
                continue  # symbol not trading on fill day; order lapses
            target_shares = (equity * order.target_weight) / open_px
            delta = target_shares - portfolio.positions.get(order.symbol, 0.0)
            if abs(delta) < 1e-9:
                continue
            slip = open_px * self.cost_model.slippage_bps / 1e4
            fill_px = open_px + slip if delta > 0 else open_px - slip
            commission = abs(delta) * fill_px * self.cost_model.commission_bps / 1e4
            fill = FillEvent(
                day=fill_day,
                symbol=order.symbol,
                shares_delta=delta,
                fill_price=fill_px,
                commission=commission,
            )
            portfolio.apply_fill(fill)
            fills.append(fill)
        return fills
