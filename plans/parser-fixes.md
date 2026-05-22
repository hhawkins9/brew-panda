# brew-panda — Parser Fixes Plan

## Status: PLANNED

## Scope

Fix 4 parser bugs and reliability issues identified in code review. All changes are surgical — no architectural shifts.

---

### Phase 1 — Bug Fixes

#### 1.1 Cask `current_version` can be a list but field is typed `str`
**File:** `parsers.py:39-42`

Homebrew's JSON schema returns `current_version` as either a string or a list of strings depending on the entry type. The code does `item["current_version"]` directly and assigns it to `latest_version: str`, violating the type annotation.

**Fix:** Extract the value safely — if it's a list, take `[0]`; otherwise use as-is:
```python
cv = item.get("current_version")
if isinstance(cv, list):
    cv = cv[0]
OutdatedPackage(
    ...
    latest_version=cv,
    ...
)
```

Apply to both the formulae loop and casks loop.

**Test:** Update `test_parsers.py:47` (`test_parses_mixed_formulae_and_casks`) to assert `result[1].latest_version == "1.91"` instead of just checking length.

---

#### 1.2 Move `import re` to module top
**File:** `parsers.py:97`

The `re` import is buried inside `parse_upgrade_output()` rather than at the module level with other imports. This works (Python resolves at call time) but breaks convention and makes it harder to see all dependencies at a glance.

**Fix:** Move `import re` to line 5, right after `from .types import ...`. Remove the inline import from inside the function body.

---

### Phase 2 — Regex Reliability

#### 2.1 Cleanup regex won't match comma-formatted numbers
**File:** `parsers.py:123`

The pattern `([\d.]+)` for matching disk space sizes won't match brew output that uses commas in large numbers (e.g., `"52,456 files"` or `"1,024GB"`). The test data uses dot-formatted decimals (`52.3MB`) so this passes tests but would fail with real production output.

**Fix:** Update the regex to accept both comma and dot as thousand separators:
```python
r"Removed\s+(\d+)\s+version(?:s)?,\s*freed\s+([\d,.]+)\s*([GMK])B"
```

This allows patterns like `8,500.23` or `1,024`. The captured string is only used for display (passed directly into the result), so no numeric conversion is needed — just pass it through as-is.

**Test:** Add a test case in `test_parsers.py` with comma-formatted output:
```python
raw = "Removed 3 versions, freed 1,024GB of disk space."
result = parse_cleanup_output(raw)
assert "1,024GB" in result
```

---

#### 2.2 Upgrade regex captures unused groups
**File:** `parsers.py:104-108`

The regex captures 4 groups but only uses the first two (`upgraded`, `reinstalled`). The other two (`uninstalled`, `newly_installed`) are captured but never referenced, which is misleading — it suggests intent to display those counts that never materializes.

**Fix:** Convert unused capture groups to non-capturing groups:
```python
r"(?:Upgrade\s+complete\.?)\s*"
r"(?:(\d+)\s+upgraded(?:,\s*(\d+)\s+reinstalled)?)"  # removed uninstalled/newly_installed groups
```

Or, if there's value in parsing them for future use, keep the captures but add a TODO comment noting they're reserved. The cleaner approach is to remove unused groups since nothing indicates these will be used soon.

**Test:** No test changes needed — behavior is identical, just fewer captured groups.

---

## Files Changed

| File | Changes |
|------|---------|
| `parsers.py` | Fix cask `current_version` handling, move `import re`, fix cleanup regex, clean up upgrade regex |
| `test_parsers.py` | Assert cask latest_version value, add comma-formatted cleanup test case |
