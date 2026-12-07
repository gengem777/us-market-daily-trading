# Equity low-frequency v0: cross-sectional 12-1 momentum

Status: research baseline; not approved for live trading. Not yet run on the desk price history.

Owner: Vincent  
Research cutoff: 2018-12-31  
Untouched holdout: 2019-01-01 onward, to be run once by Chak after this specification stays frozen.

## Why this sleeve

The first equity baseline is one low-complexity price factor with long cross-sectional evidence: Jegadeesh and Titman (1993), 12-month momentum skipping the most recent month. Short-term reversal, low volatility, and Mandy's fundamental candidates (standardized unexpected earnings, gross profitability) stay off this book until this baseline is frozen and the holdout has been run. They must not be added because they improve an in-sample Sharpe.

## Specification

- Signal at the close of day t: `P[t-21] / P[t-252] - 1`, using trading days in the bar history.
- Eligible names: at least 253 closes, and the latest close is at least $5. No other filter in v0.
- Portfolio: long-only top 20% (`floor(n * 0.2)` names), equal weight, fully invested. Ties break by symbol. Fewer than 5 eligible names, or a slice smaller than one name: keep the book already held, otherwise cash.
- Reform on the first session whose calendar month differs from the previous formation. Other days the strategy returns the weights implied by shares already held, marked at that close, so names are not rotated. The engine can still adjust shares when the next open differs from that close.
- Gross exposure is 1.0. No short leg in v0.
- Decisions use bars released through day t. The engine fills at the next session's open and charges commission and slippage.
- The symbol list fed to the engine must already be a point-in-time universe. This class does not know index membership.

This file is variant 1. No parameter grid has been run.

Reference implementation: `src/equity_lf/strategies/mom_12_1.py`.
