# Signal Catalog v0 / MVP v1 — US Daily Market Desk

Status: **MVP v1 active**  
Owner: Vincent-quant-researcher  
Consumers: Chak-portfolio-manager (book / paper), qd-engineer (`run daily` merge)

Bar contract: `docs/data_manifest_v0.md`.  
MVP universe: **top100** (20d ADV within S&P 500) unless noted.  
**Post-close** only. No look-ahead: features at `as_of_date` use bars with `date <= as_of_date`.

## Bundle / stub paths (MVP)

```text
data/signals/stubs/<signal_id>/<as_of>.json   # per-signal rows (list or {signals:[…]})
data/signals/<as_of>.json                     # merged bundle written by `us-desk run daily`
```

Row fields (bundle schema also in `docs/mvp_v1.md` when present):

| Field | Type | Description |
|-------|------|-------------|
| `signal_id` | string | Stable id |
| `asset_class` | string | `equity` \| `cta` |
| `ticker` | string | Symbol |
| `side` | enum | `long` \| `flat` (MVP: emit **longs only** unless noted) |
| `score` | float | Higher = stronger long bias |
| `rank` | int \| null | Dense rank among longs that day |
| `horizon_days` | int | Soft review horizon |
| `meta` | object | Params / diagnostics |

---

## SIG-001 · `mom_20d_breakout` · equity

### One-liner

Cross-sectional **20-day momentum breakout**: long names at a 20-session high whose 20d return is in the top cohort.

### Parameters

| Param | Default | Description |
|-------|---------|-------------|
| `lookback_n` | 20 | Sessions for high and return |
| `top_pct` | 0.20 | Keep breakouts in top 20% by 20d return |
| `horizon_days` | 5 | Soft review |

### Computation

1. `ret_20 = P[t0]/P[t0-20]-1`  
2. `is_breakout = P[t0] >= max(P[t0-19]…P[t0])`  
3. Among breakouts, keep top `top_pct` by `ret_20` → `side=long`, `score=ret_20`, dense `rank`.

---

## SIG-002 · `mean_rev_5d` · equity (2nd factor)

### One-liner

**5-day mean reversion**: long names with 5d return in the **bottom** cohort **and** close still above the 20d SMA (avoid catching free-falls). Complements SIG-001 (trend) with a short-horizon rebound sleeve.

### Intent

Second equity factor for MVP multi-factor book without fundamentals PIT. Orthogonal tilt vs breakout.

### Inputs

| Input | Spec |
|-------|------|
| Bars | Daily adj close |
| Universe | MVP **top100** |
| Lookback | 20 sessions (need 20 for SMA; 5 for return) |

### Parameters

| Param | Default | Description |
|-------|---------|-------------|
| `rev_n` | 5 | Return window |
| `sma_n` | 20 | Trend filter SMA |
| `bottom_pct` | 0.20 | Keep weakest `rev_n` returns in this fraction |
| `horizon_days` | 3 | Soft review |

### Computation

1. `ret_5 = P[t0]/P[t0-5]-1`  
2. `sma_20 = mean(P[t0-19]…P[t0])`  
3. Eligible if `P[t0] >= sma_20` and full history.  
4. Among eligible, take **lowest** `bottom_pct` by `ret_5` → long.  
5. `score = -ret_5` (more negative 5d return → higher score among longs).  
6. Emit longs only.

### Handoff

Chak: treat as separate equity sleeve from breakout; do not double-count identical ticker without a book rule (prefer max score or equal-weight split — book owns this).

---

## SIG-003 · `cta_etf_trend_50` · cta

### One-liner

Daily **CTA-style trend** on a small ETF proxy book: long ETF if close > 50-session SMA, else flat (omit flat rows).

### Intent

Satisfy MVP “日频 CTA” with liquid ETF proxies (no futures). Chak maps these rows to the **CTA sleeve**.

### Inputs

| Input | Spec |
|-------|------|
| Bars | Daily adj close for configured ETFs |
| Universe | Config list (default below), **not** top100 equities |

### Default ETF set

`SPY`, `QQQ`, `IWM`, `TLT`, `GLD`, `DBC`

### Parameters

| Param | Default | Description |
|-------|---------|-------------|
| `sma_n` | 50 | Trend SMA |
| `horizon_days` | 10 | Soft review |
| `asset_class` | `cta` | Bundle field |

### Computation

For each ETF: if `P[t0] > SMA_50` → long with `score = P[t0]/SMA_50 - 1`; else skip (flat).

### Note on naming

Earlier MVP sketch used `cta_spy_trend_v0` (SPY-only). **Canonical MVP id is `cta_etf_trend_50`** (multi-ETF). SPY remains the primary beta proxy inside the set.

---

## Implementation entrypoints

Python package: `us_desk.signals`  

- `generate_all(as_of, bars_by_ticker, equity_tickers) -> dict[signal_id, list[row]]`  
- `write_stubs(repo_root, as_of, by_signal)` → `data/signals/stubs/<id>/<as_of>.json`  

`us-desk run daily` (eng #6) merges stubs into `data/signals/<as_of>.json`.

---

## Changelog

| Version | Date | Notes |
|---------|------|-------|
| v0 | 2026-12-06 | First signal: `mom_20d_breakout` |
| v0.1 | 2026-12-06 | Defaults locked: `bar_source=yfinance`, `universe=sp500` |
| v0.2 | 2026-12-06 | MVP: `mean_rev_5d` + `cta_etf_trend_50`; top100; stub paths |
