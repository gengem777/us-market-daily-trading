"""Concrete futures CTA strategy baselines."""

from .tsmom import MultiHorizonTSMOMStrategy, TSMOMConfig, TSMOMSignalRecord

__all__ = [
    "MultiHorizonTSMOMStrategy",
    "TSMOMConfig",
    "TSMOMSignalRecord",
]
