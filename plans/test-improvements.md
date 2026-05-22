# brew-panda — Test Improvements Plan

## Status: PLANNED

## Scope

Improve test coverage and reliability by fixing gaps in existing tests and adding missing assertions. No new test infrastructure needed — just tighten what's already there.

---

### Phase 1 — Fix Existing Test Gaps

#### 1.1 Assert cask `current_version` value
**File:** `tests/test_parsers.py:47-52` (`test_parses_mixed_formulae_and_casks`)

The test passes a list for the cask's `current_version` (`"current_version": ["1.91"]`) but only asserts `len(result) == 2`. It doesn't verify the actual values, so bug #1 (cask version being a list instead of string) goes undetected.

**Fix:** Add assertions for both packages:
```python
def test_parses_mixed_formulae_and_casks(self):
    ...
    result = parse_outdated_json(json_input)
    assert len(result) == 2
    assert result[0].name == "python"
    assert result[0].latest_version == "3.13"
    assert result[1].name == "vscode"
    assert result[1].latest_version == "1.91"
```

This will fail with the current code (since `result[1].latest_version` would be `["1.91"]`, a list, not `"1.91"`), which is exactly what we want — it becomes the regression test for parser-fixes.md #1.1.

---

#### 1.2 Validate mock call order and arguments
**File:** `tests/test_pipeline.py:14-25` (`_mock_run_brew`)

The `_mock_run_brew` helper tracks call count but not which step was called or with what arguments. A test could pass even if steps run in the wrong order or with wrong args. Only `TestPipelineUserDeclines` checks args explicitly.

**Fix:** Extend `_mock_run_brew` to validate each call against an expected sequence:
```python
def _mock_run_brew(*steps):
    """Create a side_effect that validates call order and returns results."""
    calls = []
    idx = [0]
    expected_args = [
        ("update",),
        ("outdated", "--json=v2"),
        ("upgrade",),
        ("cleanup",),
        ("doctor",),
    ]

    def side_effect(*args, **kwargs):
        call_num = idx[0]
        if call_num < len(expected_args):
            assert args == expected_args[call_num], \
                f"Call {call_num + 1}: expected {expected_args[call_num]}, got {args}"
        if idx[0] < len(steps):
            rc, stdout, stderr = steps[idx[0]]
            calls.append((args, kwargs))
            idx[0] += 1
            return (rc, stdout, stderr)
        return (0, "", "")

    side_effect.calls = calls
    return side_effect
```

This adds a lightweight assertion on every call without changing test logic — all existing tests pass through as before. The `TestPipelineUserDeclines` fixture can be simplified since the mock now handles arg validation.

---

### Phase 2 — Add Missing Test Cases

#### 2.1 Test `_ask_continue()` directly
**File:** `tests/test_pipeline.py` (new test class)

`_ask_continue()` is only tested indirectly through pipeline failure paths. A dedicated unit test makes the behavior explicit and protects against future refactoring.

**Fix:** Add a test class:
```python
class TestAskContinue:
    def test_returns_false_on_abort(self, monkeypatch):
        monkeypatch.setattr("brew_panda.pipeline.Prompt.ask", return_value="abort")
        from brew_panda.pipeline import _ask_continue
        assert _ask_continue() is False

    def test_returns_true_on_continue(self, monkeypatch):
        monkeypatch.setattr("brew_panda.pipeline.Prompt.ask", return_value="continue")
        from brew_panda.pipeline import _ask_continue
        assert _ask_continue() is True
```

---

#### 2.2 Test cleanup output with comma-formatted numbers
**File:** `tests/test_parsers.py` (new test method)

The current tests only use dot-formatted decimals (`52.3MB`). Real brew output can include commas in large numbers. This test will serve as the regression guard for parser-fixes.md #2.1.

**Fix:** Add to `TestParseCleanupOutput`:
```python
def test_with_comma_formatted_numbers(self):
    raw = "Removed 5 versions, freed 1,024GB of disk space."
    result = parse_cleanup_output(raw)
    assert "1,024GB" in result
    assert "5 versions" in result
```

---

#### 2.3 Test subprocess timeout handling
**File:** `tests/test_subprocess.py` (new file) or add to existing test_pipeline.py

No current tests cover the timeout path that will be added in pipeline-robustness.md #1.1.

**Fix:** Create a small test module:
```python
from brew_panda.subprocess import run_brew
import subprocess


class TestRunBrewTimeout:
    def test_timeout_returns_failure(self, monkeypatch):
        def mock_run(*args, **kwargs):
            raise subprocess.TimeoutExpired(["brew", "upgrade"], 1)

        monkeypatch.setattr("subprocess.run", mock_run)
        rc, stdout, stderr = run_brew("upgrade", timeout=1)
        assert rc == 1
        assert "timed out" in stderr.lower()
```

---

## Files Changed

| File | Changes |
|------|---------|
| `tests/test_parsers.py` | Assert cask latest_version, add comma-formatted cleanup test |
| `tests/test_pipeline.py` | Validate mock call order/args, add `_ask_continue()` tests |
| `tests/test_subprocess.py` | New file — timeout handling test |
