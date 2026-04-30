"""Orchestration pipeline — the step-by-step brew maintenance flow."""

from __future__ import annotations

import time

from rich.console import Console
from rich.prompt import Confirm, Prompt

from .parsers import parse_doctor, parse_outdated_json
from .subprocess import run_brew
from .types import OutdatedPackage, RunResult, RunSummary
from .ui import create_progress, print_summary, show_doctor, show_outdated


def _ask_continue() -> bool:
    """Ask user whether to continue after a failure."""
    answer = Prompt.ask(
        "[red]Step failed. Continue or abort?[/]",
        choices=["continue", "abort"],
        default="abort",
    )
    return answer == "continue"


def run() -> None:
    """Run the full brew maintenance pipeline."""
    console = Console()
    summary = RunSummary()
    start = time.monotonic()

    # Step 1: brew update
    with create_progress() as progress:
        task = progress.add_task("Updating Homebrew...", total=None)
        rc, stdout, stderr = run_brew("update", check=False)
        progress.update(task, completed=True, description="Update complete")

    if rc != 0:
        console.print(f"[red]brew update failed:[/]\n{stderr}")
        summary.results.append(
            RunResult(step="update", status="failed", details=stderr.strip()[:200])
        )
        if not _ask_continue():
            print_summary(RunSummary(results=summary.results, total_seconds=time.monotonic() - start))
            return
    summary.results.append(
        RunResult(step="update", status="success", details=stdout.strip()[:200])
    )

    # Step 2: brew outdated --json=v2
    rc, stdout, stderr = run_brew("outdated", "--json=v2", check=False)
    if rc != 0:
        console.print(f"[red]brew outdated failed:[/]\n{stderr}")
        summary.results.append(
            RunResult(step="outdated", status="failed", details=stderr.strip()[:200])
        )
        if not _ask_continue():
            print_summary(RunSummary(results=summary.results, total_seconds=time.monotonic() - start))
            return

    packages = parse_outdated_json(stdout)

    if packages:
        show_outdated(packages)
        if not Confirm.ask("Upgrade now?"):
            print_summary(RunSummary(results=summary.results, total_seconds=time.monotonic() - start))
            return
    else:
        console.print("[green]Already up to date.[/]")

    summary.results.append(
        RunResult(step="outdated", status="success", details=f"{len(packages)} packages found")
    )

    # Step 3: brew upgrade
    with create_progress() as progress:
        task = progress.add_task("Upgrading packages...", total=None)
        rc, stdout, stderr = run_brew("upgrade", check=False)
        progress.update(task, completed=True, description="Upgrade complete")

    if rc != 0:
        console.print(f"[red]brew upgrade failed:[/]\n{stderr}")
        summary.results.append(
            RunResult(step="upgrade", status="failed", details=stderr.strip()[:200])
        )
        if not _ask_continue():
            print_summary(RunSummary(results=summary.results, total_seconds=time.monotonic() - start))
            return

    details = stdout.strip()[:200] or "upgrade completed"
    summary.results.append(
        RunResult(step="upgrade", status="success", details=details)
    )

    # Step 4: brew cleanup
    with create_progress() as progress:
        task = progress.add_task("Running cleanup...", total=None)
        rc, stdout, stderr = run_brew("cleanup", check=False)
        progress.update(task, completed=True, description="Cleanup complete")

    if rc != 0:
        console.print(f"[red]brew cleanup failed:[/]\n{stderr}")
        summary.results.append(
            RunResult(step="cleanup", status="failed", details=stderr.strip()[:200])
        )
        if not _ask_continue():
            print_summary(RunSummary(results=summary.results, total_seconds=time.monotonic() - start))
            return

    details = stdout.strip()[:200] or "cleanup completed"
    summary.results.append(
        RunResult(step="cleanup", status="success", details=details)
    )

    # Step 5: brew doctor
    with create_progress() as progress:
        task = progress.add_task("Running doctor...", total=None)
        rc, stdout, stderr = run_brew("doctor", check=False)
        progress.update(task, completed=True, description="Doctor complete")

    warnings = parse_doctor(stdout)
    if warnings:
        show_doctor(warnings)

    status = "success" if not any(w.severity == "error" for w in warnings) else "warning"
    summary.results.append(
        RunResult(step="doctor", status=status, details=f"{len(warnings)} warning(s)")
    )

    # Final summary
    elapsed = time.monotonic() - start
    summary.total_seconds = elapsed
    console.print()
    print_summary(summary)
