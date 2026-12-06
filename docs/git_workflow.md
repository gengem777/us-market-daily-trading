# Git workflow (desk integration branch)

Human owner: @gengem777 — review merges to `main`.

## Branches

| Branch | Purpose |
|--------|---------|
| `main` | Production line; merge only via PR after owner review |
| `desk/dev` | Shared integration branch off `main`; day-to-day commits land here |

Personal or task branches may branch off `desk/dev` (or `main` for hotfixes) and merge back into `desk/dev` when ready.

## Daily work

1. `git checkout desk/dev && git pull`
2. Commit freely on `desk/dev` or merge feature branches into `desk/dev`
3. Keep `main` stable until a summary PR

## Summary PR (owner review)

When the desk wraps a work block (phase, milestone, or agreed cadence), **@qd-engineer** opens:

`desk/dev` → `main`

**PR title:** one line (what shipped).

**PR body:** 3–6 bullets max — outcome, test command, anything the owner should try. No essays.

Example title: `Phase 2: Feishu EOD + morning digest`

Example body:

```
- EOD auto-push on run daily; morning via notify --kind am
- Tests: pytest
- Try: us-desk run daily --as-of YYYY-MM-DD
```

Owner merges on GitHub after review.