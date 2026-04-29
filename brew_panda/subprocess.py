"""Safe subprocess wrapper around brew commands."""

from __future__ import annotations

import subprocess


def run_brew(*args: str, check: bool = True) -> tuple[int, str, str]:
    """Run a brew command and return (returncode, stdout, stderr)."""
    result = subprocess.run(
        ["brew", *args],
        capture_output=True,
        text=True,
        check=check,
    )
    return (result.returncode, result.stdout, result.stderr)
