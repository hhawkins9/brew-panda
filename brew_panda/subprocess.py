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


def run_brew_streaming(*args: str, echo=print) -> tuple[int, str]:
    """Run a brew command, streaming output to the terminal as it arrives.

    Unlike ``run_brew``, this does not hide output behind a buffer: each line
    is passed to ``echo`` (default ``print``) the moment brew emits it, so the
    user can follow long-running commands and see any interactive prompts.
    stderr is merged into stdout; stdin is inherited so ``sudo``/cask prompts
    work. Returns ``(returncode, full_output)`` for downstream parsing.
    """
    proc = subprocess.Popen(
        ["brew", *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    captured: list[str] = []
    assert proc.stdout is not None
    for line in proc.stdout:
        captured.append(line)
        echo(line.rstrip("\n"))
    proc.wait()
    return (proc.returncode, "".join(captured))
