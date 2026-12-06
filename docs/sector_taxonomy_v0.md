# US equity sector taxonomy v0

Version: **0.1** · Owner: fundamental desk · Last updated: 2026-12-06 (US/Eastern calendar for trading days)

This document is the **canonical sector label set** for daily briefs, watchlists, and fundamental tags. v0 uses **GICS Level 1 (11 sectors)** as the spine, plus **desk theme tags** for cross-sector narratives.

## 1. GICS Level 1 sectors (11)

| GICS code | Sector (EN) | 中文简称 | Primary ETF (liquid) | Brief scope |
|-----------|-------------|----------|----------------------|-------------|
| 10 | Energy | 能源 | XLE | E&P, refiners, oilfield services, integrated oils |
| 15 | Materials | 材料 | XLB | Chemicals, metals & mining, packaging, construction materials |
| 20 | Industrials | 工业 | XLI | Aerospace & defense, machinery, transports, professional services |
| 25 | Consumer Discretionary | 可选消费 | XLY | Retail, autos, restaurants, leisure, durables |
| 30 | Consumer Staples | 必需消费 | XLP | Food, beverage, household & personal products, tobacco |
| 35 | Health Care | 医疗 | XLV | Pharma, biotech, devices, providers, services |
| 40 | Financials | 金融 | XLF | Banks, insurance, diversified financials, capital markets |
| 45 | Information Technology | 信息技术 | XLK | Software, semis, hardware, IT services |
| 50 | Communication Services | 通信服务 | XLC | Media, entertainment, interactive media, telecom |
| 55 | Utilities | 公用事业 | XLU | Electric, gas, water, multi-utilities |
| 60 | Real Estate | 房地产 | XLRE | REITs, real estate management & development |

**Rules (v0)**

- Every US equity in the brief uses **exactly one** GICS L1 sector (from vendor or manual override in watchlist).
- ETF moves cite the **sector ETF** in the table when discussing basket beta, not single names only.
- Sub-industry detail is optional in v0; add GICS L2 in v1 if the desk needs finer grouping.

## 2. Desk theme tags (orthogonal to GICS)

Apply **zero or more** theme tags when a name or story is driven by a macro or narrative bucket that spans sectors.

| Tag ID | Label (EN / 中文) | Typical sectors | Use when |
|--------|-------------------|-----------------|----------|
| `rates` | Rates & duration / 利率敏感 | Financials, Utilities, Real Estate, Tech (long duration) | Fed path, yields, curve, mortgage rates |
| `ai_infra` | AI infrastructure / AI 基础设施 | Tech, Industrials, Utilities | CapEx, power, datacenter, semis, cloud |
| `ai_apps` | AI applications / AI 应用 | Tech, Comm Services, Discretionary | Software monetization, ads, productivity tools |
| `energy_transition` | Energy transition / 能源转型 | Energy, Utilities, Materials, Industrials | Power demand, grids, LNG, renewables policy |
| `china_macro` | China demand & policy / 中国宏观 | Materials, Tech, Discretionary, Staples | Trade, consumption, supply chain, ADRs |
| `fiscal_defense` | Fiscal & defense spend / 财政与国防 | Industrials, Tech | Budget, contracts, onshoring |
| `consumer_health` | Consumer health / 消费强弱 | Discretionary, Staples | Retail sales, confidence, pricing power |
| `credit_stress` | Credit & regional banks / 信用压力 | Financials | CRE, spreads, loan growth, charge-offs |
| `biopharma_flow` | Biopharma catalysts / 药审与管线 | Health Care | FDA, trials, M&A, GLP-1/obesity complex |
| `mag7` | Mega-cap leadership / 巨头权重 | Tech, Comm Services, Discretionary | Index concentration, earnings from top weights |

**Rules (v0)**

- Tags appear in brief **headline lines** and watchlist rows; they do not replace GICS sector.
- If a story is sector-wide (e.g. “banks earnings season”), tag `credit_stress` or sector name only—avoid tag spam.

## 3. Mapping workflow (for Mandy brief + Vincent/Chak consumers)

1. **Universe**: US-listed common equity + ADRs in the desk watch universe (defined with Vincent in `data_manifest_v0`).
2. **Sector**: Assign GICS L1 at EOD or from static reference file (v1: `config/sector_map.csv`).
3. **Themes**: Manual tags on watchlist names; optional auto-rules later (e.g. semis capEx → `ai_infra`).
4. **Brief**: Section “分板块要闻” is organized by **GICS sector order** (table above); cross-cutting macro goes under “宏观” with theme tags noted.

## 4. Open questions (v0 → v1)

- Confirm vendor for GICS (Bloomberg / Refinitiv / public free proxy) once data manifest is fixed.
- Whether to split **Semiconductors** as a pseudo-bucket in brief (still GICS L2 under Tech) for AI workflow.
- ADR sector: use **underlying business sector**, flag `ADR` in watchlist column.

## 5. References (public)

- [MSCI GICS structure](https://www.msci.com/our-solutions/indexes/gics) — sector definitions
- Sector ETF tickers: State Street SPDR sector suite (XL*)