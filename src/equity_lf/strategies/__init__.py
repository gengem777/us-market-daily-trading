"""Concrete equity low-frequency strategy baselines."""

from .mom_12_1 import CrossSectionalMom12_1, Mom12_1Config, Mom12_1Record

__all__ = [
    "CrossSectionalMom12_1",
    "Mom12_1Config",
    "Mom12_1Record",
]
