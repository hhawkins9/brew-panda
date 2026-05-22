# descriptions-and-upgrade-details

## Branch
`feature/descriptions-and-upgrade-details`

## Why
Two gaps in the current UI:

1. The Outdated Packages panel shows no description for casks or third-party tap
   formulae. `brew outdated --json=v2` omits `desc` for casks entirely and
   inconsistently for tap formulae. `brew info --json=v2` always includes it.

2. After upgrading, the Run Summary only shows a count ("4 packages upgraded").
   The raw `brew upgrade` stdout contains per-package `old -> new` lines that
   we currently discard. Users can't tell which packages changed or which were
   pulled in as dependencies.

## Changes

### `brew_panda/types.py`
- Add `UpgradedPackage` dataclass (slots=True):
  `name: str`, `old_version: str`, `new_version: str`,
  `description: str = ""`, `package_type: Literal["formula", "cask"] = "formula"`
- Add `UpgradeResult` dataclass (slots=True):
  `summary: str`, `packages: list[UpgradedPackage]`

### `brew_panda/parsers.py`
- Add `parse_info_descriptions(json_output: str) -> dict[str, str]`
  Parses `brew info --json=v2` output. Iterates both `"formulae"` and `"casks"`
  arrays. Returns `{name: desc}` mapping. Keys are the bare name (after last `/`)
  so tap-qualified names like `anomalyco/tap/opencode` map to `"opencode"`.
  Returns `{}` on `JSONDecodeError`.
- Change `parse_upgrade_output(stdout: str) -> str`
  to `parse_upgrade_output(stdout: str) -> UpgradeResult`
  Existing summary-string logic becomes `UpgradeResult.summary`.
  New: extract per-package lines via
  `r"^(\S+)\s+([\d._][\w._-]*)\s+->\s+([\d._][\w._-]*)$"` (MULTILINE).
  Each match → `UpgradedPackage(name, old_version, new_version)`.
  On empty/unparseable output `packages` is `[]`.
- Move `import re` from line 103 to module top (existing P1 item, free to fix
  here since we're touching the file).

### `brew_panda/ui.py`
- Add `show_upgraded(packages: list[UpgradedPackage], explicit: set[str]) -> None`
  Renders a Panel titled "Upgraded Packages".
  Two sections inside one table, separated by a blank row:
  1. Explicit upgrades — rows where `pkg.name in explicit`
  2. Dependencies — rows where `pkg.name not in explicit`, rendered dim
  Columns: Name (+ description if present, same `— desc` pattern as
  `show_outdated`), Type (F/C), Old Version, New Version.
  If `packages` is empty, skip rendering entirely.
- Update import line to include `UpgradedPackage`.

### `brew_panda/pipeline.py`
**Between step 2 (outdated) and `show_outdated`:**
- Call `run_brew("info", "--json=v2", *[p.name for p in packages], check=False)`
- Call `parse_info_descriptions(stdout)` → `desc_map`
- Back-fill: for each `pkg` in `packages`, if `pkg.description == ""`,
  set `pkg.description = desc_map.get(pkg.name.split("/")[-1], "")`

**Between step 3 (upgrade) finish and summary append:**
- Change `details = parse_upgrade_output(stdout)` →
  `upgrade_result = parse_upgrade_output(stdout)`
- Build `explicit_names: set[str]` = `{p.name.split("/")[-1] for p in packages}`
- Collect dep names = names in `upgrade_result.packages` not in `explicit_names`
- If dep names non-empty:
  call `run_brew("info", "--json=v2", *dep_names, check=False)` →
  merge result into `desc_map`
- Back-fill descriptions on `upgrade_result.packages` using merged `desc_map`
  (explicit packages already have descriptions from the pre-upgrade call)
- Call `show_upgraded(upgrade_result.packages, explicit_names)`
- Build summary detail string:
  `"<name1>, <name2> (+ N deps)"` if deps exist,
  else `"<name1>, <name2>"`, else fall back to `upgrade_result.summary`
  (the count string) when `packages` is empty.
- Use that string as `RunResult.details` for the upgrade step.

### `tests/test_parsers.py`
- Update `TestParseUpgradeOutput`: all assertions currently comparing to `str`
  must change to compare against `UpgradeResult.summary` and
  `UpgradeResult.packages`.
- Add cases for `parse_upgrade_output` that assert extracted package list:
  names, old/new versions, empty list on unparseable output.
- Add `TestParseInfoDescriptions`:
  formulae with desc, casks with desc, tap-qualified name key normalisation,
  missing desc field, empty JSON, invalid JSON.

## Design decisions

**Two `brew info` calls vs one.**
We need descriptions before the upgrade (for the Outdated panel) and possibly
after (for dep packages that weren't in the outdated list). Rather than one
large post-upgrade call that blocks showing the Outdated panel until after
upgrade, we split: one pre-upgrade call for outdated packages, one
post-upgrade call for deps only (and only when deps exist). Most runs have
zero deps in the upgrade output so the second call is free.

**Dep detection via name cross-reference.**
`brew upgrade` stdout uses short names (`opencode`, not
`anomalyco/tap/opencode`). The outdated list uses fully-qualified names.
We normalise by taking the suffix after the last `/` on both sides.
This is reliable for the common case. A theoretical collision (two taps
with the same short name) would mis-classify a dep as explicit — acceptable
since the consequence is only cosmetic (wrong section in the panel).

**`show_upgraded` single table, two sections.**
A blank separator row is simpler than two separate tables/panels and keeps
the visual weight the same as the existing Outdated panel.

## Impact surface

- `parse_upgrade_output` return type changes `str → UpgradeResult`.
  Only caller: `pipeline.py:98`. Updated in this plan.
- `TestParseUpgradeOutput` tests all currently assert `str`. Updated here.
- `show_outdated` in `ui.py` — no changes, descriptions already supported.
- `RunResult.details` type is `str` — unchanged, we produce a string.
- `run_brew` is called two extra times (once pre-upgrade, once post-upgrade
  for deps). No change to `subprocess.py`.

## Done-when
- `show_outdated` displays descriptions for casks and tap formulae.
- After upgrade, a new "Upgraded Packages" panel appears showing per-package
  old→new versions, with explicit upgrades and dependencies visually separated.
- Run Summary upgrade details show package names (e.g.
  `libgit2, opencode (+ 2 deps)`) instead of just a count.
- All existing tests pass. New tests for `parse_info_descriptions` and
  updated `TestParseUpgradeOutput` pass.

## Testing

**Automated**
```
python -m pytest tests/
```
Run between each file's changes. Expect failures in `TestParseUpgradeOutput`
immediately after changing the return type; fix tests before moving to the
next file.

**Manual smoke test**
After implementation, run `brew-panda` (or `python -m brew_panda`) on a
machine with at least one outdated formula. Verify:

1. Outdated panel shows `name — description` for all packages (including
   any casks or tap formulae present).
2. After confirming upgrade, "Upgraded Packages" panel appears.
3. Panel has two sections if any deps were upgraded; single section if not.
4. Run Summary upgrade details show package names, not just a count.

To test the dep separation path without waiting for a real dep upgrade,
temporarily hard-code a name mismatch in `explicit_names` to force a row
into the deps section, verify the dim styling, then revert.

## Rollback
All changes are isolated to display/parsing logic. No state is persisted.
To roll back: `git revert` or delete the branch. The pipeline still runs
correctly without the new panel — the only functional change is the two
extra `brew info` subprocess calls, which are read-only.
