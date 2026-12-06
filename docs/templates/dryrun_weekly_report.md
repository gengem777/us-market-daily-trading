# Dry-run Weekly Report — Template

Owner: Chak-portfolio-manager  
Cadence: weekly (US equity calendar week)  
Mode: **paper / dry-run only**

Copy this file to `reports/dryrun/YYYY-Www.md` (or paste a filled summary into `#us-daily-market-desk`) and fill every `{{placeholder}}`.

---

## Header

- **Week**: {{YYYY-Www}} ({{Mon date}} → {{Fri date}}, US sessions)
- **NAV start**: {{nav_start}}
- **NAV end (mark)**: {{nav_end}}
- **Book logic version**: `us_daily_book_v0` + signal catalog `{{catalog_version}}`
- **Logic changes this week**: {{yes/no — one line each}}

---

## 1. PnL summary (placeholder)

| Metric | Value |
|--------|-------|
| Period PnL ($) | {{pnl_usd}} |
| Period return | {{pnl_pct}} |
| Max drawdown (intra-week) | {{mdd}} |
| Hit rate (closed ideas) | {{wins}}/{{closed}} |
| Turnover (notional / NAV) | {{turnover}} |
| Cash avg | {{cash_avg_pct}} |

*Until eng marks exist, leave metrics as `TBD` and attach manual marks if any.*

---

## 2. Positions (end of week)

| Symbol | Side | Target wt | Filled wt | Avg entry | Mark | Unrealized | Thesis tag |
|--------|------|-----------|-----------|-----------|------|------------|------------|
| {{SYM}} | long | {{%}} | {{%}} | {{px}} | {{px}} | {{$}} | brief/signal id |

**Exits / flats this week**

| Symbol | Exit date | Reason | Realized |
|--------|-----------|--------|----------|
| {{SYM}} | {{date}} | signal flat / risk / other | {{$}} |

---

## 3. Signals consumed

| Date | signal_id | Symbol | Side | Action taken | Notes |
|------|-----------|--------|------|--------------|-------|
| {{date}} | {{id}} | {{SYM}} | long/flat | enter/add/trim/exit/hold | {{…}} |

**Signals ignored / blocked**

| Date | signal_id | Symbol | Blocker | Owner follow-up |
|------|-----------|--------|---------|-----------------|
| {{date}} | {{id}} | {{SYM}} | missing fields / risk-off gate / data gap | Vincent / eng / Chak |

---

## 4. Brief & risk notes

- Macro bias path (M→F): {{e.g. neutral → risk-off Thu}}
- Sector tilts: {{…}}
- Risk events observed: {{…}}
- Limit breaches / near-breaches: {{none | list}}
- Kill-switch: {{off | on + reason}}

---

## 5. Process checklist

- [ ] All trading days have Mandy brief on file (or noted gap)
- [ ] All trading days have Vincent signal summary (or noted gap)
- [ ] Chak posted daily “logic changed?” notes
- [ ] Caps in `us_daily_book_v0` §5 respected (or exception logged)
- [ ] No live orders attempted

---

## 6. Next week plan

1. {{keep / trim / research focus}}
2. {{signal or data dependency}}
3. {{open question for gengem777 if any}}

---

## 7. Engineering needs for dry-run (Chak → qd-engineer)

Interfaces / jobs still required so this report can leave “TBD” mode. Checkboxes are the backlog; uncheck means not ready.

### Market data

- [ ] Daily OHLCV for book universe (adjusted close) with `as_of` date API or table
- [ ] Corporate actions / split awareness (or documented “raw only” caveat)
- [ ] Symbol master (active listing flag)

### Research I/O

- [ ] Path or schema for Mandy brief JSON/MD in repo (`data/briefs/…`)
- [ ] Path or schema for Vincent signal instances (`data/signals/…`)
- [ ] Schema validation (reject incomplete signal rows)

### Book & simulation

- [ ] `book_target` write/read (date-keyed)
- [ ] Paper fill assumption: next open / same close — **need one default**
- [ ] Position ledger + cash ledger
- [ ] Mark-to-market job (EOD)
- [ ] PnL + drawdown aggregation for weekly report
- [ ] Limit checker (single-name / sector / gross / cash floor)

### Ops

- [ ] Config for NAV seed, caps, max names (e.g. `config/risk_v0.yaml`)
- [ ] Audit log: which signal/brief versions produced which target
- [ ] CI stub that validates sample brief + signal → target dry-run fixture

**Assumptions Chak will use until eng replies**

1. Fills at **next session open** (if open unavailable, prior close × 1.0 with “stale” flag).
2. No commissions/slippage in v0 (report as 0; add later).
3. Long-only; shorts ignored if present.

---

## Changelog

| Date | Author | Note |
|------|--------|------|
| 2026-12-06 | Chak-portfolio-manager | v0 template created |
