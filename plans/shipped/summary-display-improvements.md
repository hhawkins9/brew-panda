# Plan: Summary Display Improvements

Roadmap items: Move total time out of summary table, Package descriptions, Cask vs Formula distinction.

## Changes Overview

Three changes across three files. Items 2 and 3 both touch `OutdatedPackage`, so they're combined into one dataclass change.

### Files changed
| File | Lines touched | Scope |
|------|--------------|-------|
| `brew_panda/ui.py` | ~5 | Summary table layout + outdated table column |
| `brew_panda/types.py` | 2 | Two new fields on `OutdatedPackage` |
| `brew_panda/parsers.py` | ~10 | Set type and description when building packages |

No changes to `pipeline.py`, `cli.py`, or `subprocess.py`. Zero blast radius on the orchestration flow.

---

## Change 1: Move total time out of summary table

**File:** `brew_panda/ui.py`

### What
- Remove line 72 (`table.add_row("", "", f"Total time: ...")`) from `print_summary()`
- Add elapsed time as the Panel subtitle on line 75

### Before
```python
    table.add_row("", "", f"Total time: {summary.total_seconds:.1f}s")

    console = Console()
    console.print(Panel(table))
```

### After
```python
    console = Console()
    console.print(Panel(table, subtitle=f"Run complete ({summary.total_seconds:.1f}s)"))
```

**Tests:** No test changes needed. `test_pipeline.py` patches `print_summary` entirely, so no unit tests touch this code path directly.

---

## Change 2: Package descriptions + Cask/Formula distinction

Both items share the same dataclass change and follow the same pattern (add field → parse it → display it). Combined into one implementation.

### Step A: Add fields to `OutdatedPackage`

**File:** `brew_panda/types.py`, after line 13

```python
@dataclass(slots=True)
class OutdatedPackage:
    name: str
    installed_version: str
    latest_version: str
    pinned: bool = False
    description: str = ""          # NEW
    package_type: Literal["formula", "cask"] = "formula"  # NEW
```

### Step B: Parse the new fields in `parsers.py`

**File:** `brew_panda/parsers.py`

The JSON already separates formulae and casks into different arrays. The `desc` field exists on formula entries (not casks). Two changes needed:

1. Pass `package_type` when building each dataclass — `"formula"` for the first loop, `"cask"` for the second.
2. Read `item.get("desc", "")` for formulae; casks don't have a `desc` field in this JSON output.

**Formula loop (around line 31-37):**
```python
        packages.append(
            OutdatedPackage(
                name=item["name"],
                installed_version=installed[0],
                latest_version=item["current_version"],
                pinned=item.get("pinned", False),
                description=item.get("desc", ""),
                package_type="formula",
            )
        )
```

**Cask loop (around line 46-52):**
```python
        packages.append(
            OutdatedPackage(
                name=item["name"],
                installed_version=installed[0],
                latest_version=item["current_version"],
                pinned=item.get("pinned", False),
                description="",
                package_type="cask",
            )
        )
```

### Step C: Display in `show_outdated()`

**File:** `brew_panda/ui.py`, add a column after "Name" and use it to show the description.

Add a new column and format each row as `<name> — <description>` when present, or just `<name>` when empty (casks have no desc):

```python
def show_outdated(packages: list[OutdatedPackage]) -> None:
    """Render outdated packages as a Table inside a Panel."""
    table = Table(title="Outdated Packages")
    table.add_column("Name", style="cyan")
    table.add_column("Type", style="dim", width=6)
    table.add_column("Installed", style="dim")
    table.add_column("Latest", style="green")

    for pkg in packages:
        name = pkg.name
        if pkg.description:
            name = f"{pkg.name} — {pkg.description}"
        type_tag = pkg.package_type[0].upper()  # "F" or "C"
        table.add_row(name, type_tag, pkg.installed_version, pkg.latest_version)

    console = Console()
    console.print(Panel(table, title="Upgrade Available"))
```

---

## Test changes

### `tests/test_parsers.py`

Update existing tests to assert the new fields:

- `test_parses_formulae`: add `assert result[0].package_type == "formula"` and `assert result[0].description == ""` (existing test JSON has no `desc`)
- `test_parses_casks`: add `assert result[0].package_type == "cask"` and `assert result[0].description == ""`
- Add new test `test_parses_formula_description`: JSON with `"desc": "a package manager"` on a formula entry, assert it's captured

### `tests/test_pipeline.py`

No changes needed. All tests patch `show_outdated` and `print_summary`, so the display changes are fully isolated from pipeline tests.

---

## Verification

```
pytest tests/ -v
```

All existing tests should pass with the new field defaults. New test for description parsing adds coverage for the new parser logic.
