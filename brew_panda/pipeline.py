"""Orchestration pipeline — the step-by-step brew maintenance flow."""

from __future__ import annotations

import time

from rich.console import Console
from rich.prompt import Confirm, Prompt

from .parsers import (
    parse_cleanup_output,
    parse_doctor,
    parse_outdated_json,
    parse_update_output,
    parse_upgrade_output,
)
from .subprocess import run_brew
from .types import OutdatedPackage, RunResult, RunSummary
from .ui import create_progress, finish_step, print_summary, show_doctor, show_outdated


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
    progress = create_progress()
    with progress:
        task = progress.add_task("Updating Homebrew...", total=None)
        rc, stdout, stderr = run_brew("update", check=False)
    finish_step(progress, task, "Update", rc == 0)

    if rc != 0:
        console.print(f"[red]brew update failed:[/]\n{stderr}")
        summary.results.append(
            RunResult(step="update", status="failed", details=stderr.strip()[:200])
        )
        if not _ask_continue():
            print_summary(RunSummary(results=summary.results, total_seconds=time.monotonic() - start))
            return
    summary.results.append(
        RunResult(step="update", status="success", details=parse_update_output(stdout) if rc == 0 else stderr.strip()[:200])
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
    progress = create_progress()
    with progress:
        task = progress.add_task("Upgrading packages...", total=None)
        rc, stdout, stderr = run_brew("upgrade", check=False)
    finish_step(progress, task, "Upgrade", rc == 0)

    if rc != 0:
        console.print(f"[red]brew upgrade failed:[/]\n{stderr}")
        summary.results.append(
            RunResult(step="upgrade", status="failed", details=stderr.strip()[:200])
        )
        if not _ask_continue():
            print_summary(RunSummary(results=summary.results, total_seconds=time.monotonic() - start))
            return

    if rc == 0 and packages:
        upgrade_result = parse_upgrade_output(stdout)
        known_names = {pkg.name for pkg in packages}
        dep_names = [n for n in upgrade_result.upgraded_names if n not in known_names]
        show_outdated(packages, failed=set(upgrade_result.failed), dep_upgrades=dep_names)
        details = upgrade_result.summary
    else:
        details = parse_upgrade_output(stdout).summary if rc == 0 else stderr.strip()[:200]

    summary.results.append(
        RunResult(step="upgrade", status="success", details=details)
    )

    # Step 4: brew cleanup
    progress = create_progress()
    with progress:
        task = progress.add_task("Running cleanup...", total=None)
        rc, stdout, stderr = run_brew("cleanup", check=False)
    finish_step(progress, task, "Cleanup", rc == 0)

    if rc != 0:
        console.print(f"[red]brew cleanup failed:[/]\n{stderr}")
        summary.results.append(
            RunResult(step="cleanup", status="failed", details=stderr.strip()[:200])
        )
        if not _ask_continue():
            print_summary(RunSummary(results=summary.results, total_seconds=time.monotonic() - start))
            return

    details = parse_cleanup_output(stdout) if rc == 0 else stderr.strip()[:200]
    summary.results.append(
        RunResult(step="cleanup", status="success", details=details)
    )

    # Step 5: brew doctor
    progress = create_progress()
    with progress:
        task = progress.add_task("Running doctor...", total=None)
        rc, stdout, stderr = run_brew("doctor", check=False)
    finish_step(progress, task, "Doctor", rc == 0)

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
