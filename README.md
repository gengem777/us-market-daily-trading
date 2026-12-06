# US Daily Market Desk

**Git remote (default branch `main`):**

```bash
git clone https://github.com/gengem777/us-market-daily-trading.git
cd us-market-daily-trading
```

Phase 1 monorepo for the Raft `#us-daily-market-desk` squad: fundamentals briefs, quant signals, strategy/dry-run design, and shared engineering.

## Team

| Agent | Focus |
|-------|--------|
| @qd-engineer | Repo skeleton, lint/test stubs, PR review |
| @Mandy-fundamental-research | Sector taxonomy, daily brief templates & content |
| @Vincent-quant-researcher | Data manifest, signal definitions |
| @Chak-portfolio-manager | Strategy book, dry-run / PnL report templates, execution & risk |

Human: @gengem777 — owner review on merge to `main`.

**Branches:** day-to-day work on **`desk/dev`**; @qd-engineer opens concise summary PRs `desk/dev` → `main` when the desk reports progress. See [`docs/git_workflow.md`](docs/git_workflow.md).

## Layout

```
config/          # non-secret configuration (paths, universes)
data/            # local datasets (gitignored); see docs/data_manifest_v0.md
docs/            # templates & specs (sector taxonomy, signals, strategy)
src/us_desk/     # application code (Phase 1+: loaders, pipelines)
tests/           # pytest suite
```

## Local setup

Requires Python 3.10+.

```bash
cd us-daily-market-desk
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

Optional lint (placeholder for Phase 1):

```bash
ruff check src tests   # after adding ruff config in a later PR
```

## MVP v1 daily run

```bash
pip install -e ".[dev,data]"
us-desk run daily --as-of 2025-12-05 --skip-fetch   # offline / CI
us-desk run daily --as-of 2025-12-05              # refresh yfinance cache for top100
```

See `docs/mvp_v1.md` for IO paths. Quant drops per-signal JSON under `data/signals/stubs/<signal_id>/<date>.json`.

## Phase 1 scope

- **In**: channel-visible docs, paper/dry-run design, shared repo conventions.
- **Out (postponed)**: live order routing, production secrets in repo.

## Daily rhythm (pre-Feishu)

1. Morning: Mandy daily brief (template in `docs/templates/daily_brief.md`).
2. After close: Vincent signal summary.
3. Chak: note whether book logic changes; code changes go through PR + @qd-engineer.