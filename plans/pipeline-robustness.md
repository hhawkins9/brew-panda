# brew-panda — Pipeline Robustness Plan

## Status: PLANNED

## Scope

Add timeout guards, proper exit code signaling, and broader error handling to prevent the CLI from hanging or producing raw tracebacks on unexpected failures.

---

### Phase 1 — Timeout Guard

#### 1.1 Add timeout to `run_brew`
**File:** `subprocess.py:17-20`

`brew upgrade` can run for minutes. If it hangs (network issue, interactive prompt from brew itself), the CLI hangs forever with no way to recover. There is currently no timeout parameter on `subprocess.run`.

**Fix:** Add a configurable `timeout` parameter with a sensible default:
```python
def run_brew(
    *args: str,
    check: bool = False,
    timeout: int | None = 1800,  # 30 minutes — generous but prevents infinite hang
) -> tuple[int, str, str]:
```

On `subprocess.TimeoutExpired`:
- Log/print a clear message: `"brew {cmd} timed out after {timeout}s"`
- Return `(1, "", f"timed out after {timeout}s")` so the pipeline treats it as a failure and asks whether to continue

The default of 30 minutes covers even large upgrade batches. Users who know they're running something that will take longer can override via `run_brew("upgrade", timeout=7200)`.

**Test:** Add a test in `test_pipeline.py` (or a new `tests/test_subprocess.py`) that patches `subprocess.run` to raise `TimeoutExpired` and verifies the return value is `(1, "", "timed out after ...")`.

---

### Phase 2 — Exit Code Signaling

#### 2.1 `run()` should return an exit code
**File:** `pipeline.py:42`, `cli.py:30-35`

The caller in `cli.py` catches `FileNotFoundError` but can't distinguish between:
- User chose to abort → not a failure
- A step actually failed → real error worth signaling
- All steps succeeded → clean exit

Currently `run()` returns `None` and the only signal is whether an exception was raised.

**Fix:** Return an int exit code from `run()`:
```python
def run() -> int:
    ...
    return 0  # success
    ...
    return 1  # user aborted or step failed
```

Update `cli.py` to use the returned code:
```python
try:
    exit_code = run()
except FileNotFoundError:
    print("Error: 'brew' command not found. Is Homebrew installed?")
    sys.exit(1)
sys.exit(exit_code or 0)
```

This gives shell scripts and automation a proper exit code to check.

---

### Phase 3 — Broader Error Handling

#### 3.1 Catch `OSError` instead of only `FileNotFoundError`
**File:** `cli.py:30-35`

Only `FileNotFoundError` is caught. Other OS-level errors (e.g., `PermissionError` if brew can't write to its directories, or other `OSError` subclasses) would produce a raw traceback with no cleanup.

**Fix:** Catch `OSError` instead of just `FileNotFoundError`:
```python
try:
    exit_code = run()
except OSError as e:
    print(f"Error: {e}")
    sys.exit(1)
sys.exit(exit_code or 0)
```

This is a superset catch — `FileNotFoundError` is an `OSError` subclass, so it's still covered. The message will be slightly less specific ("No such file or directory" vs "brew command not found") but the tradeoff is worth it for robustness. If you want to keep the specific message, check `isinstance(e, FileNotFoundError)` inside the except block.

---

### Phase 4 — Observability (Logging)

#### 4.1 Add basic logging alongside Rich output
**File:** `subprocess.py`, `parsers.py`

All output goes to stdout via Rich print statements. There's no way to capture logs programmatically or debug issues post-mortem. The yellow warning on JSON parse failure (`parsers.py:24`) prints Rich markup to stdout, which is wrong — it should go to stderr.

**Fix:** Add a module-level logger in `subprocess.py` and use it for subprocess errors:
```python
import logging

logger = logging.getLogger("brew_panda")
```

Use `logger.warning()` or `logger.error()` instead of `print("[yellow]...[/]")` in parsers. This sends output to stderr by default and can be configured via standard Python logging (file handlers, log levels, etc.) without touching the Rich UI code.

The existing `print()` calls for Rich UI output stay as-is — they're intentional user-facing display. Only diagnostic/warning messages move to logging.

**Test:** No direct test needed. The logging module is well-tested by default; this just changes where messages go.

---

## Files Changed

| File | Changes |
|------|---------|
| `subprocess.py` | Add timeout parameter, handle TimeoutExpired, add logger |
| `pipeline.py` | Return int exit code from `run()` |
| `cli.py` | Use returned exit code, catch OSError instead of FileNotFoundError only |
| `parsers.py` | Replace print with logging for JSON parse warning |
