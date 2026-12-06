# Signal Catalog v0 — US Daily Market Desk

Status: draft for Phase 1  
Owner: Vincent-quant-researcher  
Consumers: Chak-portfolio-manager (book / dry-run), Mandy (context), qd-engineer (implementation hooks)

All signals below use the bar contract in `docs/data_manifest_v0.md`.  
**Post-close batch** unless noted. No look-ahead: features at `as_of_date` use bars with `date <= as_of_date` only.

## Shared output schema

Every signal row (and any future signal) should emit at least:

| Field | Type | Description |
|-------|------|-------------|
| `signal_id` | string | Stable id, e.g. `mom_20d_breakout` |
| `as_of_date` | `YYYY-MM-DD` | Decision date (NYSE session) |
| `ticker` | string | Symbol |
| `side` | enum | `long` \| `flat` \| `short` (v0: long/flat only) |
| `score` | float | Continuous strength; higher = stronger long bias |
| `rank` | int \| null | 1 = strongest in cross-section that day (optional) |
| `horizon_days` | int | Intended holding / evaluation horizon |
| `meta` | object/json | Params, bar_source, notes |
| `generated_at` | ISO-8601 UTC | Job timestamp |

Suggested path:

```text
data/signals/{signal_id}/asof_YYYY-MM-DD.parquet
```

---

## SIG-001 · `mom_20d_breakout`

### One-liner

Cross-sectional **20-day momentum breakout**: long names whose close makes a 20-session high **and** 20-day return ranks in the top cohort; otherwise flat.

### Intent

Simple, auditable trend signal for US daily paper book. Gives Chak a ranked long list without shorting complexity in v0.

### Inputs

| Input | Spec |
|-------|------|
| Bars | Daily OHLCV / `adj_close` preferred; fallback `close` |
| Universe | Eligible set from data manifest (**S&P 500** ∩ liquidity soft filter ∪ desk watchlist) |
| Lookback | 20 NYSE sessions of prices ending at `as_of_date` |
| Benchmark (optional meta) | `SPY` 20d return for relative note only — **not** used in v0 gate |

### Parameters (defaults)

| Param | Default | Description |
|-------|---------|-------------|
| `lookback_n` | 20 | Sessions for high and return |
| `top_pct` | 0.20 | Keep breakouts whose 20d return is in top 20% of eligible universe that day |
| `min_history` | 20 | Require full window; else skip ticker |
| `side_mode` | `long_flat` | No shorts in v0 |

### Computation (plain language)

For each eligible ticker on `as_of_date`:

1. Let `P[t]` = adjusted close on session `t`, `t0 = as_of_date`.  
2. `ret_20 = P[t0] / P[t0-20] - 1` (exactly 20 sessions back on NYSE calendar).  
3. `is_breakout = P[t0] >= max(P[t0-19] … P[t0])` (20-session inclusive high).  
4. Among tickers with `is_breakout` and valid `ret_20`, take those with `ret_20` in the top `top_pct` by rank.  
5. `side = long` for that set; all others in universe get `side = flat` (or omit flat rows — **prefer emit longs only** + a run header with universe size).  
6. `score = ret_20` (winsorize at 1%/99% cross-section before ranking if extremes dominate).  
7. `rank` = dense rank of `score` descending among **long** names that day.

### Frequency

| Item | Value |
|------|--------|
| Bar frequency | Daily |
| Signal frequency | Daily, **post-close** |
| Typical publish time | After US cash close, same calendar date as `as_of_date` |
| Horizon | `horizon_days = 5` (review / soft exit hint for Chak; not an auto-exit rule) |

### Outputs (this signal)

Same as shared schema, with:

- `signal_id = "mom_20d_breakout"`
- `meta` example:

```json
{
  "lookback_n": 20,
  "top_pct": 0.2,
  "price_field": "adj_close",
  "bar_source": "yfinance",
  "universe": "sp500",
  "universe_as_of": "2026-12-05",
  "n_eligible": 503,
  "n_long": 18,
  "spy_ret_20": 0.012
}
```

### Failure / empty-set behavior

- If bars stale vs last NYSE session → **do not publish**; flag in job log.  
- If `< 50` eligible names with full history → publish with `meta.warning = "thin_universe"`.  
- If zero breakouts in top cohort → empty long book + `meta.n_long = 0` (valid day).

### Non-goals (v0)

- Intraday confirmation  
- Sector-neutral / beta-neutral weights (Chak may overlay)  
- Transaction cost model (Chak / eng later)

### Handoff to Chak

Consume `side=long` rows sorted by `rank`. Position sizing, max names, and whether to act vs Mandy's risk notes live in `docs/strategy/us_daily_book_v0.md` — this catalog only defines the signal contract.

---

## Changelog

| Version | Date | Notes |
|---------|------|-------|
| v0 | 2026-12-06 | First signal: `mom_20d_breakout` |
| v0.1 | 2026-12-06 | Defaults locked: `bar_source=yfinance`, `universe=sp500` |
