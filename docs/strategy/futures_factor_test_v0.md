# Futures factor test v0

Status: protocol frozen before any Rank IC is computed. No market data has been pulled, so this note has no IC, t-stat, or Sharpe.

Owner: Grace for futures. Vincent owns the all-stock library and its Rank IC. The two libraries share one test shape and one independence rule. They do not share a universe.

## What this is not

The request for one hundred factors and a Rank IC on every listed stock is the stock test. It needs a point-in-time universe that includes delisted names. The current S&P 500 cache is not that universe. Futures results are not a substitute for it.

Changing a lookback and calling it a new factor does not count toward one hundred independent factors. Those variants are trials. They are logged, and they are expected to fail the correlation gate.

## Universe and clock

The owner replaced the old “research through 2018, one untouched 2019+ holdout” clock for this factor library on 2026-12-07. The three windows do not overlap. A boundary year belongs to the later window.

- Roots: the 22 outright CME Group roots in `docs/data/futures_universe_v0.md`.
- Warmup only: 2010-06-06 through 2017-12-31. These sessions can fill a 252-session return. They are not used to rank, drop, or weight factors.
- Train: 2018-01-01 through 2023-12-31. Factor definitions and the independence gate are judged here.
- Validation: 2024-01-01 through 2025-12-31. Opened only after the train set of factors is frozen. It can reject a factor. It cannot add one or choose a lookback.
- Test: 2026-01-01 through 2026-12-08. This matches the owner’s “through today.” A session enters the test only after it has closed. Opened once, after validation, and not used to change the library.
- A factor value on day t uses data that were published at or before the close of t. It is scored against the return from the next session's open to the open 5, 10, or 20 sessions later.
- Primary horizon is 5 sessions, because the frozen TSMOM rebalances every 5 sessions. Horizons 10 and 20 are reported. They are not used to pick a winner.

## Shared processing

Stock factors follow the Huatai single-factor note the desk is using: median winsorize, neutralize industry and log float cap, then standardize. The regression weight is the square root of float market cap.

Futures factors use the same three steps with two substitutions:

- Winsorize at the cross-sectional median absolute deviation, then standardize across the roots that have a value that day.
- Neutralize the asset group (equity index, rates, energy, metals, agriculture, FX), not a stock industry and not float cap. There is no float cap on these contracts.
- Rank IC is the Spearman correlation between the factor rank and the forward return rank, equal-weighted across roots. It is not cap-weighted.

Each test reports, for each horizon: mean Rank IC, IC information ratio, the long-short spread of the top and bottom groups, and the number of dates. Groups need at least 8 roots with a finite value. Fewer than that, the date is skipped and counted.

## Independence

Written before any correlation is calculated: two factors are not independent when the absolute correlation of their same-day cross-sectional values has a median above 0.70. Keep one. The kept one is the pre-registered parent, not the one with the higher in-sample IC.

The same 0.70 rule is the proposal for the stock library, so the two reports can be compared. It applies only to tests that have not yet been run.

## Factors in the futures library

These are the definitions. They are not test results.

| Id | Family | Definition | Role |
| --- | --- | --- | --- |
| F01 | Time-series momentum | Equal-weight sign of 63-, 126-, and 252-session returns | Frozen baseline |
| F02 | Carry | Annualized front-to-next log slope | Pre-registered candidate, not yet in the engine |
| F03 | Basis momentum | Front-contract 252-session return minus next-contract 252-session return | Second stage, after F01 and F02 are audited |
| F04 | Inventory change | Seasonal-percentile or weekly change in published inventory, lagged to the next session after release | Second stage, needs a release calendar |
| F05 | Hedging pressure | Commercial positioning scaled by open interest, lagged to the session after publication | Second stage, needs COT timestamps |
| F06 | Skewness | 252-session return skew | Filter only, not a return sleeve |
| F07 | Volatility | 60-session EWMA, center of mass 60 | Already used for sizing, not a separate return sleeve |

F01 through F05 are the return factors. F06 and F07 do not enter the combination. Adding a window around any of these is a trial, not a new library member.
