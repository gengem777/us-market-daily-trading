# US Daily Book — MVP v1

Owner: Chak-portfolio-manager  
Extends: `us_daily_book_v0.md`  
IO: `docs/mvp_v1.md` (`data/signals/<date>.json` → `data/paper/positions.json`)

## Goal

After `us-desk run daily`, paper state reflects **two sleeves**:

| Sleeve | Inputs | Default budget |
|--------|--------|----------------|
| **Equity** | `asset_class=equity` rows (e.g. `mom_20d_breakout` + 2nd factor) | 70% NAV |
| **CTA** | `asset_class=cta` rows (e.g. ETF trend on `SPY`/`DBC`) | 20% NAV |
| **Cash** | residual | ≥ 10% NAV |

Universe gate: equity names must be in **top100** (S&P 500 ADV); CTA tickers are ETF proxies and are **not** required to be in top100.

## Signal consumption

From the merged bundle:

1. Drop rows missing `ticker` / `side` / `signal_id`.
2. Split by `asset_class` (`equity` | `cta`; missing → treat as `equity`).
3. **Equity**: keep `side=long` only for new risk; same ticker from multiple factors → keep **highest `score`** (else first).
4. **CTA**: at most one active target per ticker; `flat` → weight 0.
5. Optional brief risk gate (`macro_bias=risk-off`): **halve** equity sleeve budget; do not open new equity names beyond prior book; CTA unchanged unless brief explicitly flags trend-off (future).

## Sizing (deterministic)

- Equal-weight longs inside the equity sleeve budget, then clamp each name to **≤ 10% NAV**.
- CTA long → full CTA sleeve budget on that ticker (MVP: usually one name).
- Gross long ≤ 100% NAV; cash = NAV − Σ position market values (weights × NAV).
- Max **3** new equity names / day vs prior book (turnover soft-cap from v0).

Fills: next-session open assumption stays with eng; paper file stores **target weights**, not fills.

## Outputs

### `data/paper/positions.json`

```json
{
  "as_of_date": "YYYY-MM-DD",
  "nav_usd": 100000,
  "cash_usd": 10000,
  "positions": [
    {"ticker": "AAPL", "side": "long", "weight": 0.14, "sleeve": "equity", "signal_ids": ["mom_20d_breakout"]},
    {"ticker": "SPY", "side": "long", "weight": 0.20, "sleeve": "cta", "signal_ids": ["cta_spy_trend_v0"]}
  ],
  "meta": {
    "book_version": "us_daily_book_mvp_v1",
    "logic_changed": false,
    "equity_budget": 0.70,
    "cta_budget": 0.20,
    "macro_bias": "neutral"
  }
}
```

### `data/paper/trades_<date>.jsonl`

One JSON object per adjustment: `enter` / `add` / `trim` / `exit` / `hold` with `ticker`, `from_weight`, `to_weight`, `sleeve`.

### EOD channel one-liner

```text
EOD YYYY-MM-DD | equity N names @ X% | CTA: SPY long 20% | cash Y% | signals=K | logic_changed=no
```

Post to `#us-daily-market-desk` after the daily run (human or bot); string also in `data/runs/<date>_summary.json` → `eod_line`.

## Weekly

Fill `docs/templates/dryrun_weekly_report.md` from paper JSON + trade logs → `docs/reports/`.

## Non-goals (MVP)

Live orders, intraday, optimizing multi-factor weights beyond equal-weight, Feishu.
