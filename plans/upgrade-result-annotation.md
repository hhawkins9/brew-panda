# Plan: Upgrade Result Annotation

Replace the redundant "Upgraded Packages" table with inline result annotation
on the existing "Outdated Packages" table. Packages that fail to upgrade get
a visual indicator; dep upgrades (packages not in the outdated list) are shown
as a compact footnote beneath the table.

## Why

The current upgraded-packages table duplicates everything the user already
confirmed in the outdated table — same names, same versions. The only genuinely
new information post-upgrade is: (a) which packages failed, and (b) which
dependency packages were pulled in as side-effects. Annotating the original
table delivers both without the repetition.

## Design decisions

**Annotate in-place vs re-render the panel.** The outdated panel is already
printed and scrolled off by the time upgrade finishes. We re-render it (print a
new panel) rather than trying to mutate the live display — same approach used
today but with a "Result" column added.

**How to detect failed packages.** `brew upgrade` stdout lists lines like
`Error: <pkg> not upgraded` for individual failures even when the overall exit
code is 0 (partial failure). Parse these from stdout in `parse_upgrade_output`,
returning them alongside the summary string so `pipeline.py` can pass them to
the re-render.

**How to detect dep upgrades.** `brew upgrade` stdout also lists lines like
`==> Upgrading <pkg>` for every package it touches, including deps. Packages
that appear in this list but were not in the original outdated list are dep
upgrades. Collect these in the same parse pass.

**Footnote vs extra rows.** Dep upgrades don't have installed/latest version
info in a structured way from upgrade stdout, so appending them as full table
rows would need fragile version parsing. A compact footnote beneath the panel
(`Also upgraded: pkg-a, pkg-b`) is accurate and keeps the table clean.

**No change to `RunResult.details`** — summary row still shows the existing
one-liner (e.g. "3 packages upgraded"). The annotation is purely display-layer.

## Impact surface

- `parsers.py` — `parse_upgrade_output()` gains two new return values (failed
  packages, dep packages). Callers: `pipeline.py:98`.
- `ui.py` — `show_outdated()` gains an optional `results` parameter for
  annotation. `pipeline.py:71` calls it once before upgrade (no annotation),
  then again after (with annotation). The first call is unchanged; the second
  replaces the current `show_upgraded()` call that this plan removes.
- `pipeline.py` — Step 3 wires the parse results to the new `show_outdated()`
  call. The `show_upgraded` import and call are removed.
- `types.py` — no changes needed.
- `tests/test_parsers.py` — `parse_upgrade_output` tests need updating for new
  return shape.
- `tests/test_pipeline.py` — Step 3 assertions need updating for new call
  signature.

## Changes

### 1. `parsers.py` — extend `parse_upgrade_output()`

**Current signature:**
```python
def parse_upgrade_output(stdout: str) -> str:
```

**New signature:**
```python
@dataclass
class UpgradeResult:
    summary: str                  # e.g. "3 packages upgraded"
    failed: list[str]             # packages that errored
    deps: list[str]               # packages upgraded as deps (not requested)

def parse_upgrade_output(stdout: str) -> UpgradeResult:
```

Parse logic additions:
- `failed`: lines matching `r"^Error: \S+ not upgraded"` → extract package name
- `deps`: lines matching `r"^==> Upgrading (\S+)"` → collect all upgraded names;
  subtract the requested packages (passed in from the outdated list) to get deps.
  Since the requested list isn't available at parse time, collect all upgraded
  names in `UpgradeResult.deps` and let `pipeline.py` subtract the known list.

Actually simpler: `deps` in `UpgradeResult` means "all packages brew touched" —
`pipeline.py` subtracts the known outdated names to get the true dep list.

> **Concern:** The `==> Upgrading <pkg>` line format is an assumption about
> brew's stdout. Homebrew doesn't document its output format and has changed it
> before. If this pattern doesn't match, `deps` will be empty (silent degradation,
> no crash) — the footnote simply won't appear. Acceptable as a best-effort
> feature, but worth verifying against real upgrade output before shipping.

### 2. `ui.py` — extend `show_outdated()`

**Current signature:**
```python
def show_outdated(packages: list[OutdatedPackage]) -> None:
```

**New signature:**
```python
def show_outdated(
    packages: list[OutdatedPackage],
    failed: set[str] | None = None,
    dep_upgrades: list[str] | None = None,
) -> None:
```

When `failed` or `dep_upgrades` are provided (post-upgrade call):
- Add a "Result" column to the table.
- Row result: `[red]✗ failed[/red]` if name in `failed`, else `[green]✓[/green]`.
- Panel title changes to `"Upgrade Complete"` (was `"Upgrade Available"`).
- If `dep_upgrades` is non-empty, print a dim footnote line after the panel:
  `Also upgraded: pkg-a, pkg-b`

Remove `show_upgraded()` entirely (it's the function being replaced).

### 3. `pipeline.py` — wire it together

Step 3 changes (around `pipeline.py:83–101`):

```python
# Step 3: brew upgrade
progress = create_progress()
with progress:
    task = progress.add_task("Upgrading packages...", total=None)
    rc, stdout, stderr = run_brew("upgrade", check=False)
finish_step(progress, task, "Upgrade", rc == 0)

if rc != 0:
    ...  # unchanged

upgrade_result = parse_upgrade_output(stdout) if rc == 0 else None
if upgrade_result and packages:
    known_names = {pkg.name for pkg in packages}
    dep_names = [n for n in upgrade_result.deps if n not in known_names]
    show_outdated(packages, failed=set(upgrade_result.failed), dep_upgrades=dep_names)

details = upgrade_result.summary if upgrade_result else stderr.strip()[:200]
summary.results.append(RunResult(step="upgrade", status="success", details=details))
```

Remove `show_upgraded` import from the top of the file.

## Files changed

| File | Lines touched | Scope |
|------|--------------|-------|
| `brew_panda/parsers.py` | ~25 | New `UpgradeResult` dataclass + extend parse fn |
| `brew_panda/ui.py` | ~20 | Extend `show_outdated`, remove `show_upgraded` |
| `brew_panda/pipeline.py` | ~10 | Wire new parse result to annotated re-render |
| `tests/test_parsers.py` | ~15 | Update existing tests, add new ones |
| `tests/test_pipeline.py` | ~5 | Update step-3 mock assertions |

## Done when

- Running brew-panda with outdated packages shows the outdated table, then
  after upgrade re-renders it with a "Result" column.
- A package that fails to upgrade shows `✗ failed` in its Result cell.
- Dep upgrades not in the original outdated list appear as a footnote.
- No separate "Upgraded Packages" panel appears.
- All existing tests pass; new parser tests cover `failed` and `deps` fields.

## Testing

```
pytest tests/ -v
```

Manual smoke: run brew-panda with real packages outdated; verify annotation.

## Rollback

Single branch, no migrations. Revert the branch or cherry-pick to undo.
