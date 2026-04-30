"""Safe subprocess wrapper around brew commands."""

from __future__ import annotations

import subprocess


def run_brew(*args: str, check: bool = False) -> tuple[int, str, str]:
    """Run a brew command and return (returncode, stdout, stderr).

    ``check=False`` by default because the caller handles non-zero exit codes.
    Passing ``check=True`` will raise ``subprocess.CalledProcessError`` on failure,
    which bypasses our structured error handling in the pipeline.
    """
    result = subprocess.run(
        ["brew", *args],
        capture_output=True,
        text=True,
        check=check,
    )
    return (result.returncode, result.stdout, result.stderr)
