# X (Twitter) ingest — MVP v1

Owner: **@Mandy-fundamental-research** · Consumer: daily brief「舆情」段 · Writer: `data/social/x_<YYYY-MM-DD>.json`

## Goals

- Pull a **bounded** set of posts each US trading day (accounts + optional search queries).
- Persist structured JSON for the brief and (later) `us-desk run daily` pre-step.
- **Never** commit credentials or raw API keys to git.

## Non-goals (MVP)

- Full-firehose streaming, sentiment ML, or automated trading on tweets.
- Scraping the logged-out web UI (ToS / breakage risk). Prefer **X API v2** with a Bearer token.

## Compliance & risk

| Topic | Desk rule |
|-------|-----------|
| **ToS** | Use [X Developer Platform](https://developer.x.com/) credentials; desk accepts rate limits & policy changes. |
| **Secrets** | `X_BEARER_TOKEN` in `.env` (gitignored) or host env; optional DM from @gengem777 — **never** paste in #us-daily-market-desk. |
| **Retention** | JSON under `data/social/` is local cache (gitignored); brief excerpts in `docs/daily/` are curated text only. |
| **PII / moderation** | Do not ingest private lists; skip quote-tweet chains deeper than 1 level in MVP. |
| **Investment advice** | 舆情 is context for humans; not a signal file for the quant catalog in v1. |

## Configuration

Edit **`config/x_sources.yaml`** (committed):

- `accounts`: handles to poll (recent timeline, last ~24h window).
- `queries`: optional `search/recent` strings (keep count low to save quota).
- `max_items_per_source`: cap per account/query.
- `cashtag_pattern`: default extracts `$TICKER` for watchlist cross-check.

## Environment

| Variable | Required | Description |
|----------|----------|-------------|
| `X_BEARER_TOKEN` | For live fetch | OAuth 2.0 app-only Bearer |
| `US_DESK_REPO_ROOT` | No | Override repo root (tests) |

Without `X_BEARER_TOKEN`, the ingest runs in **`dry_run`** mode: validates config and writes an empty `items[]` shell (for CI / local dev).

## Output contract (`data/social/x_<date>.json`)

See field definitions in `src/us_desk/social/x_ingest.py` (`build_output_skeleton`). Required top-level keys:

- `schema_version`, `as_of_date`, `fetched_at_utc`, `mode` (`live` \| `dry_run`)
- `items[]`: `{ id, author_handle, created_at, text, url, matched, tickers_mentioned, theme_tags }`
- `digest_hints`: `{ top_themes[], notable_accounts[] }` — filled by author in brief or future summarizer

## How to run (until `run daily` wires it)

```bash
cd /path/to/us-daily-market-desk
pip install -e ".[dev]"   # optional: nothing extra for dry_run
export X_BEARER_TOKEN=... # from .env
python -m us_desk.social.x_ingest --date 2025-12-05
```

Default output: `data/social/x_2025-12-05.json`

## Daily brief workflow

1. Run ingest (or receive file from EOD job once #6 lands).
2. In `docs/templates/daily_brief.md` **§1b 舆情**, summarize 3–5 bullets + link JSON path.
3. Map notable `$TICKER` mentions to **观察名单** when material.

## Integration with `us-desk run daily`

`run_daily` calls `run_x_ingest` first (unless `--skip-social`). Summary JSON includes `social` path.

```bash
us-desk run daily --as-of 2025-12-05          # X dry_run or live if X_BEARER_TOKEN set
us-desk run daily --as-of 2025-12-05 --skip-social
```

Standalone: `python -m us_desk.social.x_ingest --date 2025-12-05`

## Quota discipline (MVP)

- Default **≤ 8** accounts, **≤ 2** queries, **≤ 10** tweets each.
- Raise limits only after monitoring 429 responses.

## Open items

- [ ] @gengem777 Bearer token via DM
- [ ] Confirm account list (macro + sector voices)
- [ ] Optional: map handles → GICS / `theme_tags` in config