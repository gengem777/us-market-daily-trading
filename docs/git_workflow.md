# Git workflow

Human owner: @gengem777.

## Where work lands

Day-to-day commits go directly to `main`. Personal and task branches are retired. Do not open a new feature branch for desk work.

Roles stay the same: qd-engineer owns shared infra and code review, Grace and Vincent own strategy research, Chak runs backtests and dry-runs, Mandy supplies fundamental hypotheses. Feedback from research and backtests goes back to qd so the shared code can be iterated.

## Before pushing

1. `git checkout main && git pull`
2. Commit the change on `main`
3. If `git pull` reports conflicts, resolve them in the files you own and push the resolution. Do not leave the conflict markers in the tree.

`desk/dev` and older personal branches are historical. New work does not land there.
