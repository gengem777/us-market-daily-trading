# Futures data-source audit v0

Status: vendor fixed as Databento GLBX.MDP3. Universe and dates are frozen in `futures_universe_v0.md`. No pull until the live cost quote is at or below $100.

## Required point-in-time fields

The CTA research needs one row per contract and session:

- trade/session date and publication timestamp
- root and unique contract symbol
- open, high, low, close, and official settlement
- contract volume and open interest
- expiration, first-notice date, and last-trade date
- point value, tick size, currency, and exchange
- immutable dataset/version identifier

The publication timestamp matters: final open interest published on `t+1` cannot be used
for a decision at the close of `t`.

## Candidate sources

### 1. Databento GLBX.MDP3 — recommended first phase

- Coverage: CME, CBOT, NYMEX, and COMEX; available from 2010-06-06.
- `definition` schema supplies point-in-time instrument definitions and expirations.
- `statistics` schema supplies venue-published settlement, cleared volume, and open
  interest with reference timestamps.
- `OHLCV-1d` supplies normalized daily bars.
- Historical access is usage-priced and requires an account/API key.
- Limitation: no ICE or CFE, so coffee/sugar/cotton/Brent/VIX would require another source.

Why preferred: the 2010 start supports a pre-2019 research period plus a 2019+ holdout,
and the API exposes contract definitions and publication timestamps needed for causal rolls.

References:

- https://databento.com/docs/examples/futures/retrieving-oi-and-settlement-prices
- https://databento.com/datasets/GLBX.MDP3

### 2. CME DataMine End-of-Market Summary — official long-history alternative

- Per-contract settlement, total volume, and open interest in CSV.
- History reaches the 1970s for some CME Group exchanges.
- Final files are delivered on the following trade date when open interest is finalized.
- Historical periods are sold as one-time orders or subscriptions.

Reference: https://www.cmegroup.com/datamine.html

### 3. Barchart historical EOD — broader vendor alternative

- Exact expired-contract queries return OHLC, volume, and open interest.
- Supports nearby/continuation series, but research should download individual contracts
  and construct the roll itself.
- Requires paid credentials; exchange coverage and redistribution terms must be confirmed.

Reference: https://developer.barchart.com/market-replay-docs/api-query-types/end-of-day-queries

## Rejected as the final research source

- Yahoo Finance continuous tickers: no reliable historical contract identity or curve.
- Nasdaq Data Link `CHRIS`: deprecated in 2024 and no longer maintained.
- Free archives/Kaggle/Hugging Face samples: useful for schema and integration tests, but
  either stale, incomplete, subscription-gated, missing open interest, or lacking a
  sufficiently documented point-in-time lineage for final performance claims.

## Proposed acquisition sequence

1. Use Databento CME Group daily definitions/statistics/OHLCV from 2010 onward for the
   first research universe.
2. The phase-1 universe and the $100 quote gate are frozen in `futures_universe_v0.md`.
3. Store raw immutable responses plus hashes; derive contract calendars and active-contract
   maps without overwriting raw data.
4. Run all factor exploration only through 2018-12-31.
5. After strategy freeze, let Chak run 2019+ exactly once.
6. Add ICE/CFE only after the CME Group pipeline passes data-quality and roll audits.

No vendor credential should be committed to the repository; use environment variables and
document only the variable name.
