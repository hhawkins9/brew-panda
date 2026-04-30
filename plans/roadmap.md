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

## P0 — Fix Summary Output & Spinner

### 1. Parse step details instead of dumping raw stdout
**Files:** `pipeline.py`, `ui.py`

Summary rows for upgrade, cleanup, and update are dumping raw `brew` stdout (truncated at 200 chars). They should show clean, human-readable one-liners:

- **upgrade** → `"5 packages upgraded"` (parse count from output)
- **cleanup** → `"freed 8.5MB, removed 3 cached files"` (parsed from output)
- **update** → `"Already up to date"` or `"Updated successfully"`

Don't just truncate raw stdout at 200 chars. Parse the output and produce a short summary string for each step.

### 2. Move total time out of the summary table
**File:** `ui.py`

`print_summary` adds total time as a row in the table, making it look like part of the doctor step's details. Move it to the panel title/subtitle instead — e.g., `"Run complete (21.1s)"` in the panel border.

### 3. Replace frozen spinner with clean status line
**File:** `ui.py` (`create_progress`)

After each step completes, the spinner character stays frozen in scrollback (⠸, ⠇, etc). When a step finishes, replace the spinner line with a clean status line like `✓ Update complete` or `✗ Upgrade failed` — no leftover spinner frames.

## Display Improvements

### Package Descriptions
Every Homebrew formula has a `desc` field in its JSON metadata. Currently brew-panda only shows package names, but it should also display descriptions to help users identify what each package does when scanning a list.

Example: instead of just `htop`, show `htop — an interactive process viewer`. This is especially useful when reviewing 15+ packages and you can't remember what `anomalyco/tap/opencode` even is.

### Cask vs Formula Distinction
The Homebrew JSON output separates results into `formulae` and `casks` arrays. Add a column or tag to indicate whether each package is a formula or cask, since casks (GUI apps) upgrade differently than formulae (CLI tools).
