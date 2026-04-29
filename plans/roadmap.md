# brew-panda Roadmap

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
