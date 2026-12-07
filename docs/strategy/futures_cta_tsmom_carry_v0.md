# Futures CTA v0: multi-horizon trend + carry

Status: research baseline; not approved for live trading.

Owner: Grace  
Research cutoff: 2018-12-31  
Untouched holdout: 2019-01-01 onward, to be run once by Chak after parameters freeze.

## Why these two sleeves

The first version uses two low-complexity factor families with cross-asset evidence:

1. Time-series momentum (TSMOM), implemented now as the executable baseline.
2. Futures-curve carry, implemented now as point-in-time factor utilities and awaiting
   reliable per-contract curve data before it can enter the engine.

Basis momentum and positioning factors remain second-stage candidates. They must not be
added merely because they improve the in-sample Sharpe ratio.

## TSMOM specification

- Signal horizons: 63, 126, and 252 trading days.
- Raw signal: equal-weighted average of the three trailing-return signs.
- Warm-up: no position until all three horizons are observable.
- Rebalance frequency: every five simulation days.
- Volatility: close-to-close EWMA, center of mass 60 trading days, annualized by 252.
- Sizing: each instrument emits a standalone 10% annualized risk unit:

  `target_notional = NAV × 10% × raw_signal / estimated_annual_volatility`

- Contracts:

  `target_contracts = target_notional / (close × point_value)`

- Production positions are whole contracts. Portfolio risk scaling, sector caps, and
  drawdown controls are applied downstream by Chak.
- Decisions use bars released through day `t`; the engine can fill only at the next
  session's open.

Reference implementation:

- `src/futures_cta/factors.py`
- `src/futures_cta/strategies/tsmom.py`
- `tests/test_futures_cta_factors.py`

## Carry specification

The point-in-time signal is the annualized front-to-next log curve slope:

`carry = [ln(front) - ln(next)] × 365 / (next_expiry - front_expiry)`

Positive values indicate backwardation. The initial portfolio will rank carry within
asset groups and take balanced long/short tails. It will not be wired to the engine until
the dataset contains actual contract identifiers, expiry/notice dates, multipliers,
daily prices, volume, and open interest.

## Contract and roll requirements

- Select the active contract using only completed day-`t` volume/open interest; any
  switch is effective no earlier than `t+1`.
- Once switched to the next contract, do not switch back.
- Force a roll at least five trading days before first notice or last trade.
- Close the old contract and open the new one as two trades; charge both sides'
  commission and slippage.
- Use back-adjusted continuous prices for trend signals only. Fills and P&L use actual
  dated contracts so the roll spread is preserved.
- Multipliers, tick sizes, first-notice dates, and last-trade dates come from versioned
  metadata, never hard-coded strategy constants.

## Required output

The research handoff must provide one row per contract and decision date:

- `signal_asof_date`
- `decision_ts`
- `effective_date`
- `root`
- `contract`
- `sleeve`
- `raw_signal`
- `vol_est`
- `target_notional`
- `target_contracts`

## Validation protocol

1. Research and factor exploration use data through 2018 only.
2. Use annual walk-forward tests inside the research sample.
3. Freeze factors, universe rules, roll rules, and costs before the 2019+ run.
4. Report net Sharpe, maximum drawdown, Calmar, turnover, and contribution by asset group.
5. Test 1× and 2× costs, nearby parameter perturbations, asset-group removal, high
   correlation, and whipsaw regimes.
6. Log every attempted market-data variant, including failures and abandoned runs, in
   `research/experiments/futures_cta_registry.csv` for Deflated Sharpe adjustment.

## Current limitation

The repository currently has no historical per-contract futures dataset. Yahoo continuous
tickers are insufficient for true carry and roll-P&L research. Unit tests therefore use
synthetic point-in-time bars; no market-performance claim is made by this version.
