# brew-panda Roadmap

## P1 — Bug Fixes & Robustness ✅ COMPLETED

### 1. Fix `run_brew` default to `check=False` ✅ DONE
**File:** `subprocess.py`
Default is `check=True`, but every call site passes `check=False`. If a caller forgets the flag, `subprocess.run` raises `CalledProcessError` instead of returning `(returncode, stdout, stderr)`.

### 2. Guard against empty `installed_versions` in parser ✅ DONE
**File:** `parsers.py:19,29`
`item["installed_versions"][0]` crashes with `IndexError` if Homebrew returns an entry with an empty array. Add a guard or skip the entry.

### 3. Validate JSON keys before accessing them ✅ DONE
**File:** `parsers.py:18,20,29,30`
Parser assumes `"name"`, `"installed_versions"`, and `"current_version"` always exist. If Homebrew's JSON schema changes, this raises unhandled `KeyError`.

### 4. Parse doctor output from stdout, not stderr ✅ DONE
**File:** `pipeline.py:110`
`brew doctor` writes analysis to **stdout**. The code does `parse_doctor(stderr or stdout)`, which parses stderr if non-empty — silently showing wrong data.

### 5. Preserve accumulated results on abort ✅ DONE
**File:** `pipeline.py:41,52,60,78,96`
When a step fails and user aborts, the code prints a *new* `RunSummary` that discards all previously accumulated results. User never sees what succeeded before the failure.

### 6. Handle JSON decode errors in parser ✅ DONE
**File:** `parsers.py:12`
`json.loads()` has no try/except. Malformed Homebrew output (network issue, timeout) crashes the tool with unhandled `JSONDecodeError`.

### 7. Guard against brew not found ✅ DONE
**File:** `subprocess.py`, `cli.py`
No handling for `FileNotFoundError` if `brew` isn't installed or not in PATH. Tool crashes with an opaque error.

## P0 — Fix Summary Output & Spinner ✅ COMPLETED

### 1. Parse step details instead of dumping raw stdout ✅ DONE
**Files:** `parsers.py`, `pipeline.py`
Added `parse_upgrade_output()`, `parse_cleanup_output()`, and `parse_update_output()` — pure functions that parse raw brew output into clean one-liners like "3 packages upgraded" or "freed 8.5GB".

### 2. Move total time out of the summary table ✅ DONE
**File:** `ui.py`
Moved total time from summary table row to panel subtitle: `"Run complete (X.Xs)"`.

### 3. Replace frozen spinner with clean status line ✅ DONE
**File:** `ui.py`, `pipeline.py`
Added `finish_step()` helper that replaces the spinner with a clean status line (`✓` or `✗`) and calls `progress.stop()` outside the context manager to prevent frozen frames in scrollback.

## Upgrade Result Annotation 🧪 IN TESTING (implemented 2026-05-11)

Replace the redundant "Upgraded Packages" table with inline result annotation
on the existing "Outdated Packages" table. Packages that fail to upgrade get a
`✗ failed` indicator in a new Result column; dep upgrades (packages not in the
original outdated list) appear as a compact footnote beneath the panel.

### 1. `UpgradeResult` dataclass + extended `parse_upgrade_output()` ✅ DONE
**File:** `parsers.py`
Returns `summary`, `failed` (packages that errored), and `upgraded_names` (all
packages brew touched — caller subtracts known outdated names to isolate deps).
Note: dep detection relies on undocumented `==> Upgrading <pkg>` stdout lines;
silent degradation (empty footnote) if format changes.

### 2. Annotated `show_outdated()` ✅ DONE
**File:** `ui.py`
Accepts optional `failed: set[str]` and `dep_upgrades: list[str]`. When present,
re-renders as "Upgrade Complete" with a Result column and a dim footnote line.

### 3. Pipeline wiring ✅ DONE
**File:** `pipeline.py`
Post-upgrade, subtracts known outdated names from `upgraded_names` to get dep
list, then calls `show_outdated()` with annotation args. No second panel.

---

## Display Improvements ✅ COMPLETED

### 1. Package Descriptions ✅ DONE
Every Homebrew formula has a `desc` field in its JSON metadata. Now shows `<name> — <description>` for formulae with descriptions; casks show just the name.

### 2. Cask vs Formula Distinction ✅ DONE
Added "Type" column to outdated table showing "F" (formula) or "C" (cask).

### 3. Total Time in Panel Subtitle ✅ DONE
Moved total time from summary table row to panel subtitle: `Run complete (X.Xs)`.
