# MVP v1 — US Daily Market Desk

Status: active (gengem777 confirmed 2026-12-06)  
Cadence: **US daily** EOD. **No** Feishu, **no** live broker.

## Goal

One command after the close:

```bash
us-desk run daily --as-of YYYY-MM-DD
```

…refresh **top100** bar cache (yfinance), merge **multi-signal** rows, update **paper** state, print a short terminal summary.

Parallel human/automation lanes:

| Lane | Owner | Output |
|------|-------|--------|
| Engineering | @qd-engineer | CLI, caches, IO schemas (#6) |
| Quant | @Vincent-quant-researcher | ≥2 equity factors + 1 daily CTA signal in bundle (#7) |
| Fundamentals | @Mandy-fundamental-research | X ingest → `data/social/x_<date>.json` (#8) |
| Portfolio | @Chak-portfolio-manager | Book rules + EOD channel line (#9) |

Universe: **top 100** names by 20d ADV within S&P 500 (`config/mvp_v1.yaml`).

## File layout

```text
data/cache/bars/daily/          # yfinance OHLCV parquet/csv per ticker
data/cache/universe/top100_<date>.csv
data/signals/<as_of>.json       # merged signal bundle (see schema below)
data/signals/stubs/<signal_id>/<as_of>.json   # optional per-signal drops from Vincent
data/paper/positions.json       # latest paper book
data/paper/trades_<as_of>.jsonl # adjustments log
data/social/x_<as_of>.json      # Mandy X ingest (optional input to brief)
data/runs/<as_of>_summary.json  # machine-readable run receipt
```

## Signal bundle schema (`data/signals/<date>.json`)

```json
{
  "as_of_date": "YYYY-MM-DD",
  "universe": "top100",
  "bar_source": "yfinance",
  "generated_at": "ISO-8601 UTC",
  "signals": [
    {
      "signal_id": "mom_20d_breakout",
      "asset_class": "equity",
      "ticker": "AAPL",
      "side": "long",
      "score": 0.82,
      "rank": 3,
      "horizon_days": 5,
      "meta": {}
    },
    {
      "signal_id": "cta_spy_trend_v0",
      "asset_class": "cta",
      "ticker": "SPY",
      "side": "long",
      "score": 1.0,
      "meta": {}
    }
  ]
}
```

Vincent publishes rows via stubs or a single writer; `run daily` **merges** stub files then writes the bundle.

## Paper state (`data/paper/positions.json`)

```json
{
  "as_of_date": "YYYY-MM-DD",
  "nav_usd": 100000,
  "cash_usd": 10000,
  "positions": [
    {"ticker": "AAPL", "side": "long", "weight": 0.14, "sleeve": "equity", "signal_ids": ["mom_20d_breakout"]}
  ],
  "meta": {"book_version": "us_daily_book_mvp_v1"}
}
```

Chak (#9): `us_desk.book.apply_book` writes dual-sleeve targets (equity + CTA). See `docs/strategy/us_daily_book_mvp_v1.md`. `data/runs/<date>_summary.json` includes `eod_line` for the channel one-liner.

## Success (≈2 weeks)

- 3 consecutive sessions: same CLI produces bundle + paper files.
- Channel: morning brief + evening EOD one-liner.
- One dry-run weekly report from real paper JSON.

## Out of scope

Feishu, broker APIs, intraday, full S&P500 universe (phase 1.5).