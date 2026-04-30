# brew-panda — Implementation Plan

## Status: ✅ COMPLETED (all 6 phases implemented)

All phases built and verified. See `roadmap.md` for post-plan improvements (P0 summary parsing, spinner fix; future state dry-run).

## File Structure

```
brew_panda/
├── __init__.py          # version = "0.1.0"
├── cli.py               # entry point: argparse, dispatch to pipeline.run()
├── types.py             # shared dataclasses (OutdatedPackage, DoctorWarning, RunResult)
├── subprocess.py        # safe subprocess wrapper around brew commands
├── parsers.py           # parse brew output (JSON + text) → structured dataclasses
├── ui.py                # rich display: progress setup, panels, summary
└── pipeline.py          # orchestration: step-by-step flow with error handling
pyproject.toml           # project config (rich as sole dependency)
```

## Data Shapes

**OutdatedPackage:**
- `name: str` — package name
- `installed_version: str` — e.g. "3.14.0"
- `latest_version: str` — e.g. "3.15.1"
- `pinned: bool = False`

**DoctorWarning:**
- `severity: Literal["error", "warning", "note"]`
- `message: str` — the warning text (multi-line joined)

**RunResult:**
- `step: str` — e.g. "update", "upgrade", "cleanup", "doctor"
- `status: Literal["success", "warning", "failed"]`
- `details: str` — human-readable summary, e.g. "12 packages upgraded"

**RunSummary:**
- `results: list[RunResult]`
- `total_seconds: float`

## Data Flow

```
cli.py ──args──► pipeline.run()
                        │
            ┌───────────┼───────────────┐
            ▼           ▼               ▼
       subprocess.py  parsers.py      ui.py
            │           │               ▲
            ▼           ▼               │
     raw brew text ──► dataclasses ────┘
                            │
                            ▼
                     RunResult objects
```

## Pipeline Steps (in `pipeline.run()`)

1. **`brew update`** — run subprocess, check exit code → `RunResult(status="success"/"failed")`. On failure: ask user to continue or abort.
2. **`brew outdated --json=v2`** — run subprocess → `parsers.parse_outdated_json()` → `list[OutdatedPackage]`. If empty: print "Already up to date", skip prompt, continue. If non-empty: show Panel with Table of packages → `Confirm.ask("Upgrade now?")`.
3. **`brew upgrade`** — if confirmed (or nothing outdated), run subprocess with Rich Progress tracking (spinner + status line) → parse output for count → `RunResult(details="12 packages upgraded")`. On failure: ask user to continue or abort.
4. **`brew cleanup`** — run subprocess → parse output for freed space / removed versions → `RunResult(details="removed 3 versions, freed 1.2 GB")`. On failure: ask user to continue or abort.
5. **`brew doctor`** — run subprocess → `parsers.parse_doctor()` → `list[DoctorWarning]` → show all in a Panel grouped by severity (errors red, warnings yellow, notes dimmed).

## UI Approach

- **Progress:** Rich `Progress` class as context manager per step. SpinnerColumn + TextColumn + expand=True. Indeterminate until done. Output printed to `progress.console` appears above the bar.
- **Panels:** `Panel` with `Table` for outdated packages (columns: name, installed → latest) and doctor warnings (columns: severity, message).
- **Summary panel:** Printed after all live contexts exit (stays in scrollback). Single Panel with table: step | status emoji (✓/⚠/✗) | details. Total run time at bottom.

## Decisions Confirmed

- Skip prompt when nothing's outdated ✓
- Ask user on failure (abort vs continue) ✓
- Default `brew cleanup` only, no extra flags ✓
- Show all doctor output ✓

## Testing Approach

Write tests where they add value. Not every module needs formal tests — use your judgment on what's worth testing and how. Prioritize:

- **Parsers** (`parsers.py`) — pure functions with clear input/output, ideal for unit tests with mock JSON/text data
- **Subprocess wrapper** (`subprocess.py`) — safe boundary around external commands
- Skip formal tests for thin wrappers (e.g., `cli.py` argparse dispatch) and visual modules (e.g., `ui.py`) where manual verification is faster

## Build Phases (Bottom-Up)

Each phase builds on the previous one, so every module has something real to import and test against.

**Phase 1 — `types.py` + `pyproject.toml`** ✅ DONE
- Shared dataclasses: `OutdatedPackage`, `DoctorWarning`, `RunResult`, `RunSummary`
- Project config with `rich` as the sole dependency
- Testable by importing; trivially correct but foundational.

**Phase 2 — `subprocess.py`** ✅ DONE
- Stdlib only (`subprocess.run`). Wrapper around brew commands.
- Returns `(returncode, stdout, stderr)`.
- Testable independently: run `brew --version`, verify output parsing works.

**Phase 3 — `parsers.py`** ✅ DONE
- Depends on `types`. Parses brew output into dataclasses.
- `parse_outdated_json(json_output) -> list[OutdatedPackage]` (from `brew outdated --json=v2`)
- `parse_doctor(raw_text) -> list[DoctorWarning]`
- Fully testable with mock data — no live brew needed.

**Phase 4 — `ui.py`** ✅ DONE
- Depends on `types` + rich. Progress setup, panels, summary rendering.
- Visual but testable by running it directly.

**Phase 5 — `pipeline.py`** ✅ DONE
- Depends on subprocess, parsers, ui, types. The orchestration glue.
- Hardest to unit test (needs real brew), easiest to verify by hand.

**Phase 6 — `cli.py` + `__init__.py`** ✅ DONE
- Thin argparse wrapper that calls `pipeline.run()`.
- Depends on pipeline. Final integration point.

## Future State

- **`--dry-run`** — show what would happen without executing anything. Useful for checking scope before committing to an upgrade.
- ~~**`-y` / `--yes`**~~ — skip all confirmation prompts. ✅ Implemented in Phase 6 (cli.py).
