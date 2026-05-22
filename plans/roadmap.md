# brew-panda Roadmap

<!-- For AI: this file is the planning index for the brew-panda project.
  - Planned items below each link to a full plan file in this directory.
  - Read the linked plan file for scope, file:line targets, design decisions, and done-when criteria.
  - Completed work is in plans/shipped/ — read those for precedent and prior decisions.
  - Don't edit source files during planning. Surface disagreements before acting.
-->

## Planned

- 📋 [Descriptions & Upgrade Details](descriptions-and-upgrade-details.md) — backfill cask/tap descriptions via `brew info` and show a per-package old→new upgrade panel
- 📋 [Parser Fixes](parser-fixes.md) — fix cask version type mismatch, regex gaps for comma-formatted numbers, and import placement
- 📋 [Pipeline Robustness](pipeline-robustness.md) — timeout guard on `run_brew`, proper exit codes, broaden error handling to `OSError`
- 📋 [Test Improvements](test-improvements.md) — tighten existing assertions, add missing coverage for timeout and `_ask_continue()`

## Shipped

See [`plans/shipped/`](shipped/) for completed plans.

---

## Git notes

**To revert the 2026-05-05 push of 3 commits to main** (`d5baafa`, `83f98a5`, `665f764`):

```bash
# Safe option — creates a new revert commit for each, keeps history clean
git revert 665f764 83f98a5 d5baafa
git push origin main

# Nuclear option — rewrites remote history (only if you're sure no one else pulled)
git reset --hard 3084713
git push --force origin main
```

The safe revert is almost always the right call. Use `--force` only if the commits haven't been shared with anyone else and you want them gone from history entirely.
