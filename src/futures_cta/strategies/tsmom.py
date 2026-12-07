"""Pre-registered multi-horizon time-series momentum baseline."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

from ..factors import ewma_annualized_volatility, multi_horizon_trend
from ..strategy import CTAContext, CTAStrategy


@dataclass(frozen=True)
class TSMOMConfig:
    """Fixed baseline parameters; do not optimize them on the holdout."""

    lookbacks: tuple[int, ...] = (63, 126, 252)
    vol_center_of_mass: float = 60.0
    annual_vol_target: float = 0.10
    annualization: int = 252
    rebalance_interval: int = 5
    vol_floor: float = 0.01
    round_contracts: bool = True

    def __post_init__(self) -> None:
        if not self.lookbacks or any(value <= 0 for value in self.lookbacks):
            raise ValueError("lookbacks must contain positive values")
        if self.vol_center_of_mass <= 0:
            raise ValueError("vol_center_of_mass must be positive")
        if self.annual_vol_target <= 0:
            raise ValueError("annual_vol_target must be positive")
        if self.annualization <= 0:
            raise ValueError("annualization must be positive")
        if self.rebalance_interval <= 0:
            raise ValueError("rebalance_interval must be positive")
        if self.vol_floor <= 0:
            raise ValueError("vol_floor must be positive")


@dataclass(frozen=True)
class TSMOMSignalRecord:
    signal_asof_date: date
    symbol: str
    raw_signal: float
    vol_est: float
    target_notional: float
    target_contracts: float


def _round_away_from_zero(value: float) -> float:
    magnitude = math.floor(abs(value) + 0.5)
    return math.copysign(float(magnitude), value)


class MultiHorizonTSMOMStrategy(CTAStrategy):
    """3/6/12-month direction ensemble with standalone volatility targeting.

    The strategy emits per-instrument risk units. Portfolio-level scaling,
    sector caps, and drawdown controls belong to the portfolio manager.
    """

    def __init__(self, config: TSMOMConfig | None = None):
        self.config = config or TSMOMConfig()
        self.records: list[TSMOMSignalRecord] = []
        self._decision_count = 0

    def target_positions(self, ctx: CTAContext) -> dict[str, float]:
        should_rebalance = self._decision_count % self.config.rebalance_interval == 0
        self._decision_count += 1
        if not should_rebalance:
            return dict(ctx.positions)

        targets: dict[str, float] = {}
        required_bars = max(self.config.lookbacks) + 1
        for symbol in ctx.symbols():
            history = ctx.history(symbol, required_bars)
            if len(history) < required_bars:
                targets[symbol] = 0.0
                continue

            closes = [bar.close for bar in history]
            raw_signal = multi_horizon_trend(closes, self.config.lookbacks)
            estimated_vol = ewma_annualized_volatility(
                closes,
                center_of_mass=self.config.vol_center_of_mass,
                annualization=self.config.annualization,
            )
            if estimated_vol is None:
                targets[symbol] = 0.0
                continue
            risk_vol = max(estimated_vol, self.config.vol_floor)
            latest_price = closes[-1]
            instrument = ctx.instrument(symbol)

            target_notional = ctx.nav * self.config.annual_vol_target * raw_signal / risk_vol
            target_contracts = target_notional / (latest_price * instrument.point_value)
            if self.config.round_contracts:
                target_contracts = _round_away_from_zero(target_contracts)
            if abs(target_contracts) < 1e-12:
                target_contracts = 0.0

            targets[symbol] = target_contracts
            self.records.append(
                TSMOMSignalRecord(
                    signal_asof_date=ctx.day,
                    symbol=symbol,
                    raw_signal=raw_signal,
                    vol_est=estimated_vol,
                    target_notional=target_notional,
                    target_contracts=target_contracts,
                )
            )
        return targets
