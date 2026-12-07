# Equity factor library v0

Code: `equity_lf.factorlib`. Futures factors stay in `futures_cta` and use `docs/strategy/futures_factor_test_v0.md`. The two tests share one shape. They do not share a universe.

This module stores factors and runs the single-factor test. It does not define the hundred factors. The symbol list must already be the names that existed that day, including names that later delisted. A result on any smaller list is not an all-market result.

## Contract

- A factor implements `CrossSectionalFactor.exposures(ctx) -> {symbol: float}`.
- A `Descriptors` object supplies, at the same close, the industry, log float cap, and float cap.
- The context holds only bars released through that close. It has no full store, and `symbols()` is the names with a bar that day, not every ticker in the file.
- Omit a name instead of inventing a value. Non-finite numbers raise.
- Register each factor once. The first registration is the parent if a later factor is redundant.

## Processing, each cross-section

1. Winsorize at the median ± 5 median absolute deviations.
2. Neutralize industry dummies and log float cap. A control with no variation is skipped. One industry level is dropped so the dummies are not collinear with the intercept.
3. Standardize to a cross-sectional z-score.

## What is reported

For horizons 5, 10, and 20 sessions, on each sample separately:

- Rank IC: Spearman of the processed exposure and the forward return. Mean, IR, t-stat, and the fraction of days above zero.
- Factor return: slope of the weighted least-squares regression of the forward return on the exposure. The weight is the square root of float cap. The reported t-stat is the t-stat of the mean daily slope.
- Long-short: equal-weight top group minus equal-weight bottom group, five groups.

The return is the next session's open to the open `horizon` sessions later. A date with fewer than 30 names is skipped. Horizons are all reported. None of them is used to choose a winner.

## Samples

The owner replaced the old research-through-2018 clock for this library on 2026-12-07. No date belongs to two samples. A boundary year belongs to the later window. A forward return whose exit falls in another sample is dropped. Bars before 2018 can warm up a lookback, and they are not used to rank, drop, or weight factors.

`run_factor_test` opens one sample per call. The default is train. Validation and test are opened by passing that sample name, each in its own call. Only the training call computes the independence gate.

| Sample | Dates | Use |
| --- | --- | --- |
| train | 2018-01-01 through 2023-12-31 | Definitions and the independence gate |
| validation | 2024-01-01 through 2025-12-31 | Open only after the training set is frozen. It can reject a factor. It cannot add one or choose a lookback |
| test | 2026-01-01 through 2026-12-08 | One run, after validation. Not used to change the library |

Days after 2026-12-08 are ignored. A session enters the test only after it has closed.

## Independence

Fixed before any stock Rank IC is run, and matching the futures rule: two factors are not independent when the median absolute correlation of their same-day processed exposures, measured on the training sample only, is above 0.70. The library lists those pairs and does not delete them. Keep the factor that was registered first, not the one with the higher training IC. A different lookback of the same factor is a trial, not a new factor.

## Train-only S&P cache

The owner limited this round to the current S&P 500 names priced with yfinance. That list is whoever is in the index on the download day. It is not the membership of 2018, and names that have left are absent. A Rank IC on it is not an all-market result.

```text
python -m equity_lf.factorlib.train_ic fetch
python -m equity_lf.factorlib.train_ic run
```

`fetch` needs the `data` extra (`yfinance`). It writes `data/universe/sp500_asof_<download-date>.csv` and `data/cache/bars/sp500_train/<ticker>.csv`. Bars start at 2013-01-01 so the frozen five-year price factors have a lookback on the first training session. The download end is 2024-01-01, which yfinance treats as exclusive, so the last stored session is in 2023. A later date raises before any request is sent. A file that already contains a later bar is loaded with that bar dropped.

The industry dummy is GICS sector. Sub-industry is stored and is not the control. Float cap is the snapshot share count times that session's own close: float shares, else shares outstanding, else market cap divided by the download-day price. A name missing a sector or a positive share count is omitted. The share count is not the count known in 2018.

`run` calls `run_factor_test` once, with `sample="train"`, on E001 through E015. It does not take a validation or test sample. The written report repeats the coverage limit. The default output is `data/runs/equity_e001_e015_train.md`, which is not committed.
