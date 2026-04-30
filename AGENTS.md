# Project Rules — brew-panda

## What it does
CLI tool that runs a Homebrew maintenance pipeline: update → outdated → upgrade → cleanup → doctor. Interactive by default (`-y` for non-interactive).

## Tech stack
- Python 3.12+, hatchling build, pytest
- Rich for all UI (progress spinners, tables, prompts)
- `subprocess.run` wrapper in `brew_panda/subprocess.py` — never call subprocess directly elsewhere

## Module structure
| File | Purpose |
|------|---------|
| `cli.py` | Entry point, argparse, `-y` flag |
| `pipeline.py` | Orchestration: the 5-step flow with error handling |
| `parsers.py` | Parse brew JSON output and doctor warnings |
| `subprocess.py` | Thin `run_brew()` wrapper |
| `types.py` | Shared dataclasses (`@dataclass(slots=True)`) |
| `ui.py` | Rich display helpers (progress, tables, summary panel) |

## Conventions
- All modules use `from __future__ import annotations`
- Dataclasses in `types.py` use `slots=True` and `Literal` types
- Details strings truncated to 200 chars: `stdout.strip()[:200]`
- Steps that can fail use `check=False`, then inspect return code manually
- Failed steps ask `_ask_continue()` before aborting
- Tests mirror source structure under `tests/`

## Adding a step to the pipeline
1. Add dataclass fields in `types.py` if needed
2. Write parser logic in `parsers.py`
3. Add UI helper in `ui.py` (if it displays anything)
4. Insert into `pipeline.py` following existing pattern: progress task → run_brew → check rc → append RunResult → _ask_continue on failure
