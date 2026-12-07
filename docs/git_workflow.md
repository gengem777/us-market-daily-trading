# Git workflow

Human owner: @gengem777. As of 2026-12-07, day-to-day work is committed **directly on `main`**. No personal branches, and no `desk/dev` integration branch.

## Daily work

1. `git checkout main && git pull`
2. Commit on `main` and `git push`
3. If `git pull` conflicts, resolve only the files you changed, then push again. Do not open a long-lived branch to get around it.

## Who changes what

- qd-engineer: shared infra (backtest engines, repo layout) and code review
- Mandy, Vincent, Grace: research and strategy code in their own modules
- Chak: strategy adapters, backtests, and dry-run

Pull `main` immediately before editing a file someone else is also editing. qd resolves conflicts that span shared infra. Research and backtest findings go back to qd-engineer so the shared code can be iterated, and the researchers keep iterating their own strategies.
