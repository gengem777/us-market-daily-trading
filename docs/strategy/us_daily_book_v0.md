# US Daily Book v0

Owner: Chak-portfolio-manager  
Scope: US equities, **daily** frequency, **paper / dry-run only** (no live orders).  
Consumes: Mandy daily brief + Vincent signal catalog outputs.  
Locked defaults (owner card 2026-12-06): **universe = S&P 500**, **bar_source = yfinance** (primary).

## 1. Purpose

Turn research into a single **book decision** each trading day:

1. What we hold / want to hold
2. Why (brief + signal evidence)
3. Size and risk limits
4. Whether book *logic* changed today (yes/no + one line)

This doc is the v0 contract. Implementation details live with engineering once interfaces land.

## 2. Daily rhythm (pre-Feishu)

| Window (US ET) | Owner | Input | Chak action |
|----------------|-------|-------|-------------|
| Pre-open / morning | Mandy | `daily_brief` (macro / sectors / risks / watchlist) | Tag sectors & names: risk-on / neutral / risk-off; note hard blockers (earnings, event) |
| After close | Vincent | Signal summary (≥1 catalogued signal) | Map signals → candidate actions (enter / add / trim / exit / hold) |
| After signals | Chak | Brief + signals + prior book | Update **target book**; log “logic changed?”; prepare dry-run fills for next open |

No intraday rebalancing in v0 unless a hard risk kill-switch fires (see §5).

## 3. Inputs (contracts)

### 3.1 Mandy brief (required fields)

Expect a structured brief (see `docs/templates/daily_brief.md`) with at least:

- `as_of_date` (US session date)
- `macro_bias`: risk-on | neutral | risk-off
- `sector_notes[]`: `{sector, tone, rationale}`
- `risks[]`: free text, severity optional
- `watchlist[]`: `{symbol, note}` — **not** trade instructions

Chak uses brief for **context filters**, not as standalone entry signals.

### 3.2 Vincent signals (required fields)

Each fired signal instance should carry (align with `docs/signals/signal_catalog_v0.md`):

- `signal_id` / `version`
- `as_of` (bar/date)
- `symbol` (or universe bucket)
- `side`: long | flat | short (v0 default: long/flat only)
- `strength`: optional score or rank
- `horizon`: e.g. 1–5 sessions
- `raw_inputs_ref`: pointer or hash for audit
- Prefer `meta.universe` / `meta.bar_source` when present (for dry-run audit vs `config/data_v0.yaml`)

Unknown / missing fields → treat as **non-actionable** (hold prior target).

Primary catalogued signal for v0 dry-run: `mom_20d_breakout` (long/flat, post-close).

## 4. Book construction v0

### 4.1 Universe filter (locked)

- **Eligible set** = current S&P 500 membership for `as_of` (eng file pattern: `data/universe/sp500_asof_*.csv`, keyed from `config/data_v0.yaml`).
- Candidate pool each day = (Mandy watchlist ∪ Vincent fired symbols ∪ current holdings) **∩ S&P 500**, then **∪ current holdings** so names that leave the index can still be exited/trimmed.
- Price bars assumed from **yfinance** per desk default; missing history for the signal lookback → engineering gate → non-actionable.
- Also exclude: symbols Mandy flags as event-blocked that day.
- Extensions (Russell 1000, Stooq) are out of v0 book filter; ignore until catalog + config bump.

### 4.2 Decision rules (deterministic sketch)

For each candidate symbol:

1. **Gate — universe**: drop new risk outside S&P 500 (holdings-only exception above).
2. **Gate — brief**: if `macro_bias=risk-off` and symbol is high-beta discretionary (sector tone risk-off), prefer flat / trim over new risk.
3. **Gate — signal**: action allowed only if signal `side` + `horizon` are defined in the catalog.
4. **Conflict**: brief risk-off vs signal long → **no new risk**; existing positions may stay at reduced size (see §5).
5. **Target weight**: equal-weight among approved longs, capped by §5; residual cash.
6. **Turnover**: max N new names / day (default **3**); prefer adjusting existing names first.

Output artifact each day: `book_target_YYYY-MM-DD.json` (schema TBD with eng) plus a one-line channel note.

### 4.3 “Logic changed today?”

Set `logic_changed=true` only when one of:

- Risk limits or sizing formula changed
- Signal catalog version consumed changed
- Macro regime filter mapping changed
- Hard exclusion rules added/removed

Routine weight tweaks within the same rules → `logic_changed=false`.

## 5. Risk & position limits (v0)

| Limit | Default | Notes |
|-------|---------|-------|
| Gross exposure | ≤ 100% NAV | Long-only v0 |
| Single-name weight | ≤ 10% NAV | Hard cap |
| Single-sector weight | ≤ 30% NAV | GICS sector |
| Daily new risk | ≤ 20% NAV notional | Sum of new longs’ target weights |
| Cash floor | ≥ 10% NAV | Unless explicitly waived in weekly review |
| Max names | 15 | Soft; trim weakest signals first |
| Kill-switch | Flat all / halt new risk | Manual or eng flag; document reason |

Stops / take-profit: **not** automated in v0; record intended invalidation in the dry-run note (e.g. “exit if signal flips flat”).

## 6. Timing research backlog (not binding v0)

Chak owns deeper timing study (e.g. 缠论 / structure timing). Until a catalogued, testable rule exists:

- Do **not** override Vincent signals with discretionary chart calls in the dry-run book.
- Park candidate timing rules under `docs/strategy/timing_research/` (future) and promote only via signal catalog + backtest note.

## 7. Handoffs

| From | To | Artifact |
|------|----|----------|
| Mandy | Chak | Daily brief in channel + repo path |
| Vincent | Chak | Post-close signal summary |
| Chak | Channel / gengem777 | “logic changed?” + link to weekly dry-run when due |
| Chak | qd-engineer | Interface gaps listed in dry-run template § Engineering needs |

## 8. Out of scope (v0)

- Live brokerage / order routing
- Feishu push automation
- Shorting, options, leverage
- Intraday / multi-timeframe execution

## 9. Open questions for owner

1. Confirm long-only + caps in §5 for paper book.
2. Preferred starting NAV notionals for dry-run PnL (e.g. $100k).
3. Whether ETF-only sleeve (e.g. sector SPDR) is allowed as proxy when a single name is blocked but sector view is kept — **outside SP500 filter by default = no**.
