# brew-panda — Bug Fix & Robustness Plan

## Status: COMPLETED (all phases implemented)

## Scope

Fix 7 bugs/design issues and add robustness guards identified in code review. All changes are surgical — no architectural shifts.

---

### Phase 1 — Subprocess & Error Guards ✅ DONE

**Files:** `subprocess.py`, `cli.py`

#### 1.1 Fix `run_brew` default (`subprocess.py`)
Change `check: bool = True` to `check: bool = False`. Every call site already passes the flag explicitly, so this is a safe default change. Document why.

**Done:** Default changed to `False`, docstring added explaining callers handle exit codes.

#### 1.2 Guard against brew not found (`cli.py`)
Wrap `pipeline.run()` in a try/except for `FileNotFoundError`. Print a clean message and exit with code 1:
```
Error: 'brew' command not found. Is Homebrew installed?
```

**Done:** Try/except added around `run()`, prints clean message, exits with code 1.

---

### Phase 2 — Parser Robustness ✅ DONE

**Files:** `parsers.py`

#### 2.1 Validate JSON keys (`parse_outdated_json`)
Before accessing `item["name"]`, check the key exists. Skip entries that are missing required fields rather than crashing. Use `.get()` with defaults or an explicit `if "name" in item` guard.

Required fields: `name`, `installed_versions`, `current_version`.

**Done:** `all(k in item for k in required_keys)` guard added for both formulae and casks loops.

#### 2.2 Guard empty `installed_versions` (`parse_outdated_json`)
Check `item.get("installed_versions")` is non-empty before indexing `[0]`. Skip entries with no installed version — they're not meaningful for the outdated list anyway.

**Done:** `installed = item.get("installed_versions") or []` followed by empty check added.

#### 2.3 Handle JSON decode errors (`parse_outdated_json`)
Wrap `json.loads()` in try/except `json.JSONDecodeError`. On failure:
- Print a warning to console (don't crash)
- Return an empty list
- Let the pipeline continue — if outdated parsing fails, the user can still proceed to upgrade

**Done:** Try/except around `json.loads()`, prints yellow warning, returns empty list.

---

### Phase 3 — Pipeline Fixes ✅ DONE

**File:** `pipeline.py`

#### 3.1 Fix doctor output stream (`pipeline.py:110`)
Change `parse_doctor(stderr or stdout)` to `parse_doctor(stdout)`. Brew doctor writes its analysis to stdout; stderr may contain unrelated warnings that would corrupt the parse.

**Done:** Changed to `parse_doctor(stdout)`.

#### 3.2 Preserve results on abort (all early-return paths)
Append a "failed" RunResult before asking to continue, so if the user aborts, they see what happened. Apply this pattern to all 4 failure paths (update, outdated, upgrade, cleanup).

**Done:** All 4 failure paths now append `RunResult(step=..., status="failed", ...)` before `_ask_continue()`.

---

### Phase 4 — Consistency Polish ✅ DONE / ⏸ SKIPPED

**Files:** `pipeline.py`, `types.py`

#### 4.1 Add `slots=True` to `RunSummary` (`types.py:30`)
All other dataclasses use `@dataclass(slots=True)`. Add it for consistency and marginal memory savings.

**Done:** Added `slots=True` to `RunSummary`.

#### 4.2 Consistent fallback messages (`pipeline.py:82,99`)
Both upgrade and cleanup steps hardcode their fallback details strings ("upgrade completed", "cleanup completed"). Standardize to a generic `"step completed"` pattern or derive from the step name. Minor — low priority.

**Skipped:** Low-priority polish, deferred to future iteration.

---

## Testing Strategy

Per the existing plan, prioritize testing parsers since they're pure functions:

1. **`parsers.py`** — Write unit tests with mock JSON/text data covering:
    - Normal outdated JSON (formulae + casks)
    - Missing keys in JSON entries
    - Empty `installed_versions` arrays
    - Malformed JSON input
    - Doctor output with errors, warnings, notes, and multi-line details

2. **`subprocess.py`** — Test with `brew --version` (trivial). The real value is confirming the `check=False` default works as expected.

3. **`pipeline.py`** — Hard to unit test (needs real brew). Verify by hand after fixes. Use `unittest.mock.patch` on `run_brew` if writing integration tests later.

## Files Changed

| File | Changes |
|---|---|
| `subprocess.py` | Default `check=False`, docstring update |
| `cli.py` | Try/except for FileNotFoundError around `pipeline.run()` |
| `parsers.py` | Key validation, empty list guard, JSON decode error handling |
| `pipeline.py` | Doctor stdout fix, append failed results before abort prompts |
| `types.py` | Add `slots=True` to `RunSummary` |
