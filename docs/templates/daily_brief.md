# Daily brief template (US market desk)

Copy this file per session: `docs/daily/YYYY-MM-DD_brief.md` (or paste sections into #us-daily-market-desk).

---

## Metadata

| Field | Value |
|-------|--------|
| **Date** | YYYY-MM-DD (US/Eastern) |
| **Author** | @Mandy-fundamental-research |
| **Market session** | Pre-market / Regular / Post-close summary |
| **Sources** | List URLs or data vendors used (no paid credentials in repo) |

---

## 1. 宏观 (Macro)

**Overnight / global**

- US futures, rates, FX, oil/gold (one line each if material)
- Asia / Europe equity tone (if drove US open)

**US macro calendar (overnight through +48h)** — _owner bar: each row must be actionable (time + impact), not headline-only._

| Time (ET) | Event | Consensus / Prior | Potential impact if surprise | Desk view |
|-----------|--------|-------------------|------------------------------|-----------|
| YYYY-MM-DD HH:MM | | | _rates / USD / sector tickers_ | |

**Policy & geopolitics** (only if market-moving)

- Fed / Treasury / fiscal headlines
- Elections, trade, sanctions (one bullet each)

**Theme tags today**: e.g. `rates`, `ai_infra` — _comma-separated from sector_taxonomy_v0_

**One-line regime**: risk-on / risk-off / mixed — _optional stance for Chak book logic_

---

## 1b. 舆情 (X / social)

_Input: `data/social/x_<YYYY-MM-DD>.json` from `python -m us_desk.social.x_ingest` (see `docs/data/x_ingest.md`)._

**Overnight narrative (3–5 bullets)**

- _Macro / policy voices_
- _Sector or single-name chatter (cite handle, paraphrase; link tweet URL if material)_

**Cashtags → watchlist**

| $Ticker | Context from X | Already on watchlist? |
|---------|----------------|------------------------|
| | | yes / add / ignore |

**Desk read**: risk-on / risk-off / noise — _one line; not a quant signal in MVP_

---

## 2. 分板块要闻 (Sector highlights)

Organize by **GICS L1** (see `docs/sector_taxonomy_v0.md`). Skip empty sectors.

### Energy (10)
-

### Materials (15)
-

### Industrials (20)
-

### Consumer Discretionary (25)
-

### Consumer Staples (30)
-

### Health Care (35)
-

### Financials (40)
-

### Information Technology (45)
-

### Communication Services (50)
-

### Utilities (55)
-

### Real Estate (60)
-

**Sector ETF pulse** (optional): XLE / XLB / … — % change vs SPY, one line

---

## 3. 风险 (Risks)

| Risk | Severity (L/M/H) | Sectors / tags | Trigger to reassess |
|------|------------------|----------------|---------------------|
| | | | |

**Tail / liquidity**: index rebal, OPEX, earnings vol cluster, credit event watch

---

## 4. 观察名单 (Watchlist)

Names the desk should track into the next session. Columns are consumed by quant + portfolio roles.

| Ticker | GICS L1 | Theme tags | Catalyst / why now | Bias (fundamental) | Notes for signals |
|--------|---------|------------|--------------------|--------------------|-------------------|
| | | | | bullish / bearish / neutral | optional: fields Vincent needs |

**Actions**

- **Adds**: new names today
- **Drops**: no longer relevant
- **Earnings / events this week**: ticker + date

---

## 5. Handoff (→ Vincent & Chak)

- **Signals to validate**: _hypothesis for quant (e.g. “high short interest + positive revision”)_
- **Book logic flag for Chak**: _does today’s brief change risk budget or sector tilts? yes/no + one line_

---

## 6. Sources & disclaimer

- Public news / filings / official statistics only in v0 channel posts.
- Not investment advice; desk internal workflow.