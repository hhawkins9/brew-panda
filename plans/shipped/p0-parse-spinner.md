# P0 — Parse Step Details & Fix Spinner

## Status: TODO

## Problem

Two issues in the final summary output and live display:

1. **Raw stdout dumped into summary** — upgrade, cleanup, and update steps store truncated raw `brew` output (`stdout.strip()[:200]`) as their details. The summary table shows ugly fragments instead of clean one-liners like "3 packages upgraded" or "freed 8.5MB".
2. **Frozen spinner in scrollback** — when the Rich Progress context exits, the last spinner frame character (⠸, ⠇, etc.) stays visible in the terminal output instead of being replaced with a clean status line.

## Phases

### Phase 1: Parsers + Tests (low risk)

Pure functions with no side effects on existing behavior. Easy to verify in isolation. If these are wrong, nothing breaks at runtime yet.

**Files:** `parsers.py`, `tests/test_parsers.py`

### Phase 2: UI Fix + Pipeline Wiring (higher risk)

Touches orchestration flow and changes how progress is managed (moving `finish_step()` outside the `with` block). Layer this on top only after Phase 1 passes.

**Files:** `ui.py`, `pipeline.py`

## Changes

### 1. Add parsers for upgrade, cleanup, update output (`parsers.py`) — Phase 1

#### `parse_upgrade_output(stdout: str) -> str`

Parse `brew upgrade` stdout into a human-readable summary string.

Typical `brew upgrade` output ends with a line like:
```
Upgrade complete. 3 upgraded, 1 reinstalled, 2 uninstalled, 0 newly installed.
```

Or when nothing needs upgrading:
```
Already up to date.
```

Parsing strategy:
- Strip the output and check if it contains "Already up to date" → return `"Already up to date"`
- Otherwise, search for the summary line matching pattern `Upgrade complete.` or similar — extract counts from the last paragraph/before that line
- Fall back to counting lines containing version patterns (`\S+\s+\d[\d.]*\.\d+.*->`) if no summary line found
- Return `"upgrade completed"` as final fallback

Return values:
| Input | Output |
|-------|--------|
| `Already up to date.` | `"Already up to date"` |
| `Upgrade complete.\n3 upgraded, 1 reinstalled...` | `"3 packages upgraded (1 reinstalled)"` |
| Empty / unparseable | `"upgrade completed"` |

#### `parse_cleanup_output(stdout: str) -> str`

Parse `brew cleanup` stdout into a human-readable summary string.

Typical output:
```
Removing: /usr/local/Cellar/python@3.11/3.11.6... (2,456 files, 52.3MB)
Removing: /usr/local/Caskroom/google-chrome/119.0... (1 file, 250MB)
Success: No older than 2 days versions need removal.

Removed 3 versions, freed 8.5GB of disk space.
```

Parsing strategy:
- Search for the summary line matching `Removed N version(s), freed X.XX[GMK]B` using regex
- Extract count and size from that line
- Fall back to counting "Removing:" lines if no summary line found
- Return `"cleanup completed"` as final fallback

Return values:
| Input | Output |
|-------|--------|
| `Removed 3 versions, freed 8.5GB of disk space.` | `"freed 8.5GB (3 versions)"` |
| `Removing:\n.../foo...\nRemoving:\n.../bar...` | `"removed 2 cached files"` |
| Empty / unparseable | `"cleanup completed"` |

#### `parse_update_output(stdout: str) -> str`

Parse `brew update` stdout into a short summary.

Typical output:
```
Updated Homebrew from abc1234 to def5678.
Updated 2 taps.
==> Updated Formulae
git curl
Already up to date.
```

Parsing strategy:
- Strip and check for "Already up to date" → return `"Already up to date"`
- Otherwise, look for "Updated N tap(s)" or "Updated Homebrew from X to Y" → return first match
- Fall back to `"update completed"`

Return values:
| Input | Output |
|-------|--------|
| `Already up to date.` | `"Already up to date"` |
| `Updated 2 taps.\n==> Updated Formulae...` | `"updated 2 taps"` |
| Empty / unparseable | `"update completed"` |

### 2. Fix frozen spinner (`ui.py`) — Phase 2

The issue: Rich's `Progress` context manager leaves the last spinner frame visible when exiting because it doesn't clear the task line after stopping.

**Solution:** Add a helper function that replaces the spinner with a clean status line and calls `progress.stop()` explicitly.

```python
def finish_step(progress: Progress, task_id: int, description: str, success: bool) -> None:
    """Replace spinner with clean status and stop progress cleanly."""
    symbol = "[green]✓[/green]" if success else "[red]✗[/red]"
    progress.update(task_id, completed=True, description=f"{description} {symbol}")
    progress.stop()
```

### 3. Wire parsers + refactor progress into pipeline (`pipeline.py`) — Phase 2

**Parser wiring (update step ~line 47):**
```python
# Before:
details=stdout.strip()[:200]
# After:
details=parse_update_output(stdout) if rc == 0 else stderr.strip()[:200]
```

**Parser wiring (upgrade step ~line 90):**
```python
# Before:
details = stdout.strip()[:200] or "upgrade completed"
# After:
details = parse_upgrade_output(stdout) if rc == 0 else stderr.strip()[:200]
```

**Parser wiring (cleanup step ~line 110):**
```python
# Before:
details = stdout.strip()[:200] or "cleanup completed"
# After:
details = parse_cleanup_output(stdout) if rc == 0 else stderr.strip()[:200]
```

**Progress refactor (each step):**
```python
# Before:
with create_progress() as progress:
    task = progress.add_task("Updating Homebrew...", total=None)
    rc, stdout, stderr = run_brew("update", check=False)
    progress.update(task, completed=True, description="Update complete")

# After:
progress = create_progress()
with progress:
    task = progress.add_task("Updating Homebrew...", total=None)
    rc, stdout, stderr = run_brew("update", check=False)
finish_step(progress, task, "Update", rc == 0)
```

Import the three new parsers and `finish_step` at the top of `pipeline.py`.

### 4. Tests (`tests/test_parsers.py`) — Phase 1

Add test classes for the three new parsers:

**`TestParseUpgradeOutput`:**
- `test_already_up_to_date` — input contains "Already up to date." → returns `"Already up to date"`
- `test_with_counts` — input has summary line with counts → parses and formats correctly
- `test_empty_output` — empty string → returns `"upgrade completed"`

**`TestParseCleanupOutput`:**
- `test_with_freed_space` — input has "Removed N versions, freed X.XXGB" → returns formatted string
- `test_removing_lines_only` — only "Removing:" lines, no summary → counts them
- `test_empty_output` — empty string → returns `"cleanup completed"`

**`TestParseUpdateOutput`:**
- `test_already_up_to_date` — input contains "Already up to date." → returns `"Already up to date"`
- `test_with_taps_updated` — input has "Updated N taps" → returns formatted string
- `test_empty_output` — empty string → returns `"update completed"`

## Files changed

| File | Phase | Changes |
|------|-------|---------|
| `brew_panda/parsers.py` | 1 | Add `parse_upgrade_output()`, `parse_cleanup_output()`, `parse_update_output()` |
| `tests/test_parsers.py` | 1 | Add test classes for the three new parsers (9 tests) |
| `brew_panda/ui.py` | 2 | Add `finish_step()` helper |
| `brew_panda/pipeline.py` | 2 | Import new parsers + `finish_step`, replace `stdout.strip()[:200]` with parser calls, refactor progress handling |

## Order of implementation

1. **Phase 1 — Parsers** (`parsers.py`) — pure functions, easy to test in isolation
2. **Phase 1 — Tests** (`test_parsers.py`) — verify parser logic before wiring into pipeline
3. **Phase 2 — UI helper** (`ui.py`) — add `finish_step()`
4. **Phase 2 — Pipeline** (`pipeline.py`) — wire parsers + refactor progress handling
5. Run full test suite to ensure nothing breaks
