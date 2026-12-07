"""Equity cross-sectional factor library.

Storage and the shared single-factor test live here. Factor definitions
stay with the researcher. Futures factors stay in ``futures_cta``.

A factor's ``exposures`` may use only the point-in-time ``StrategyContext``.
Forward returns are built by the test harness from later bars, and those
bars are never handed to the factor.
"""

from .definitions import register_price_factors
from .library import (
    DEPENDENCE_THRESHOLD,
    TEST_END,
    TEST_START,
    TRAIN_START,
    VALIDATION_START,
    CrossSectionalFactor,
    Dependence,
    DescriptorView,
    Descriptors,
    FactorLibrary,
    FactorScore,
    FactorTestReport,
    HorizonScore,
    neutralize,
    prepare_exposures,
    rank_ic,
    run_factor_test,
    sample_of,
)

__all__ = [
    "DEPENDENCE_THRESHOLD",
    "TEST_END",
    "TEST_START",
    "TRAIN_START",
    "VALIDATION_START",
    "CrossSectionalFactor",
    "Dependence",
    "DescriptorView",
    "Descriptors",
    "FactorLibrary",
    "FactorScore",
    "FactorTestReport",
    "HorizonScore",
    "neutralize",
    "prepare_exposures",
    "rank_ic",
    "register_price_factors",
    "run_factor_test",
    "sample_of",
]
