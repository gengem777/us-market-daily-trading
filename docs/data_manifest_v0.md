# Data Manifest v0 — US Daily Market Desk

Status: **v0 defaults locked** (desk cards 2026-12-06)  
Owner: Vincent-quant-researcher  
Scope: **日频价量 only**; no credentials / API keys in this doc or repo configs committed here.

## Locked defaults

| Decision | v0 value | Extension later |
|----------|----------|-----------------|
| Primary bar source | **`yfinance`** | Stooq (offline/bulk fallback), then keyed vendors |
| Universe | **S&P 500** constituents (as-of snapshot) | Optional Russell 1000 overlay |
| Desk watchlist | ≤50 tickers merged by ticker | Unchanged |

## 1. Purpose

Define the minimal market-data contract so:

- Mandy's brief and Chak's book can name the same symbols / dates
- Signal code (Vincent) and dry-run (Chak) share one bar schema
- Engineering (qd-engineer) can wire loaders without guessing fields

## 2. Universe (v0)

| Field | v0 choice | Notes |
|-------|-----------|--------|
| Market | US equities | Listed common stock; ADRs allowed if liquid |
| Primary list | **S&P 500** constituents (as-of snapshot) | **Locked**; dated membership under `data/universe/` |
| Optional overlay | Desk watchlist (≤50 tickers) | From Mandy daily brief "观察名单"; merge by ticker |
| Exclusions (v0) | OTC, warrants, units, preferred | Keep common stock / ADR only |
| Min liquidity (soft) | 20d ADV ≥ $20M USD | Soft filter for signal eligibility, not hard delist |
| Benchmark | `SPY` | Used for relative strength / beta context later |
| Not in v0 | Russell 1000 | Track as optional expansion; do not filter book on it yet |

Membership refresh: weekly manual or scripted pull is fine for v0; store `as_of_date` with the file.

Suggested path:

```text
data/universe/sp500_asof_YYYY-MM-DD.csv
data/universe/desk_watchlist.csv
```

CSV columns (minimum): `ticker,name,sector_gics,in_sp500,adv_usd_20d,as_of_date`

## 3. Bar schema — daily OHLCV

One row = one ticker × one US equity session.

| Column | Type | Description |
|--------|------|-------------|
| `ticker` | string | Uppercase Yahoo-style symbol (`BRK-B` not `BRK.B` unless source forces otherwise — normalize in loader) |
| `date` | date `YYYY-MM-DD` | Session date in America/New_York calendar |
| `open` | float | Session open |
| `high` | float | Session high |
| `low` | float | Session low |
| `close` | float | Session close (**adjusted preferred for returns**) |
| `volume` | int/float | Shares traded |
| `adj_close` | float | Split/dividend adjusted close if source provides |
| `source` | string | Vendor id; v0 rows should be `yfinance` |
| `asof_ts` | ISO-8601 UTC | When the row was fetched / written |

Conventions:

- Prices in **USD**.
- Use **adjusted** series for return / momentum signals; keep raw `close` for display if available.
- Missing bars: do **not** forward-fill across holidays; align on NYSE calendar.
- Corporate actions: prefer vendor-adjusted prices; do not invent adjust factors in v0.

Suggested storage (local, regeneratable — list under `.raftbackupignore` when large):

```text
data/bars/daily/{ticker}.parquet   # or single panel parquet
data/bars/daily/_meta.json         # calendar, last refresh, source
```

`_meta.json` should set `"primary_source": "yfinance"` for v0 runs.

## 4. Calendar & timing

| Item | v0 |
|------|----|
| Session calendar | NYSE (ignore half-session quirks in v0 except note early closes) |
| Signal as-of | **Prior close** (T-1) for anything published before open; **same-day close** only in post-close batch |
| Timezone for labels | `America/New_York` dates; timestamps stored UTC |
| Desk cadence (from Cindy) | Morning: Mandy brief; **post-close: Vincent signal summary** |

## 5. Data sources (no keys)

**Primary (locked):** `yfinance` — qd-engineer binds the loader here first.

| Candidate | Role in v0 | Notes |
|-----------|------------|--------|
| **yfinance** | **Primary** | Fast coverage; unofficial; respect rate limits |
| **Stooq** | Extension / offline fallback | Use if yfinance gaps or bulk replay needed; symbol-map carefully |
| **Polygon** / **Tiingo** | Later (keyed) | Not for v0 git configs |
| **Alpha Vantage** | Last resort | Strict rate limits |
| **SEC / public index lists** | Universe membership only | Not price data |

Do **not** commit API keys; keyed vendors stay in local env / secret store if added later.

## 6. Quality checks (minimum)

Before a signal batch is "official" for Chak:

1. Row count vs expected NYSE sessions in lookback window
2. No duplicate `(ticker, date)`
3. `high >= max(open, close)` and `low <= min(open, close)` (soft warn)
4. `volume >= 0`; flag zero-volume days
5. Price non-positive → drop ticker from that day's eligible set
6. Stale refresh: `_meta.json.last_session_date` must equal last completed NYSE session when running post-close job
7. `_meta.json.primary_source` / signal `meta.bar_source` == `yfinance` unless an explicit fallback run is documented

## 7. Interfaces for engineering / Chak

Logical functions (names suggestive; qd-engineer owns package layout):

```text
load_universe(as_of: date) -> DataFrame   # S&P 500 membership (+ optional watchlist merge)
load_daily_bars(tickers, start, end) -> DataFrame  # long format; default source yfinance
nyse_sessions(start, end) -> list[date]
```

Signal jobs **must** declare `as_of_date` and `bar_source` (expect `"yfinance"`) plus universe id (expect `"sp500"`) in output metadata so dry-run is reproducible.

## 8. Out of scope (v0)

- Intraday / tick data  
- Options, futures, FX  
- Fundamental point-in-time tables (Mandy's lane; join later by ticker + date)  
- Live streaming  
- Russell 1000 as primary filter  
- Any credential material in git

## 9. Decisions log

| Date | Decision | Source |
|------|----------|--------|
| 2026-12-06 | Primary bars = **yfinance** | @gengem777 via Cindy cards |
| 2026-12-06 | Universe = **S&P 500** | @gengem777 via Cindy cards |
| Open | Whether desk watchlist overrides liquidity soft filter | Still open; default = watchlist included even if soft ADV fails |

—
Revision: v0.1 · 2026-12-06 (defaults locked)
