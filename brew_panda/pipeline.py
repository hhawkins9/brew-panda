"""Orchestration pipeline — the step-by-step brew maintenance flow."""

from __future__ import annotations

import time

from rich.console import Console
from rich.prompt import Confirm, Prompt

from .parsers import (
    parse_cleanup_output,
    parse_doctor,
    parse_info_descriptions,
    parse_outdated_json,
    parse_update_output,
    parse_upgrade_output,
)
from .subprocess import run_brew, run_brew_streaming
from .types import OutdatedPackage, RunResult, RunSummary
from .ui import create_progress, finish_step, print_summary, show_doctor, show_outdated, show_upgraded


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
    desc_map: dict[str, str] = {}

    if packages:
        _, info_stdout, _ = run_brew("info", "--json=v2", *[p.name for p in packages], check=False)
        desc_map = parse_info_descriptions(info_stdout)
        for pkg in packages:
            if not pkg.description:
                pkg.description = desc_map.get(pkg.name.split("/")[-1], "")

        show_outdated(packages)
        if not Confirm.ask("Upgrade now?"):
            print_summary(RunSummary(results=summary.results, total_seconds=time.monotonic() - start))
            return
    else:
        console.print("[green]Already up to date.[/]")

    summary.results.append(
        RunResult(step="outdated", status="success", details=f"{len(packages)} packages found")
    )

    # Step 3: brew upgrade — streamed live so the user can follow progress and
    # respond to any sudo/cask prompts (a spinner would hide both).
    console.rule("[bold]Upgrading packages")
    rc, stdout = run_brew_streaming("upgrade", echo=console.out)
    stderr = stdout  # streamed output merges stderr; reuse it for failure detail
    console.print(f"Upgrade {'[green]✓[/green]' if rc == 0 else '[red]✗[/red]'}")

    if rc != 0:
        console.print(f"[red]brew upgrade failed:[/]\n{stderr}")
        summary.results.append(
            RunResult(step="upgrade", status="failed", details=stderr.strip()[:200])
        )
        if not _ask_continue():
            print_summary(RunSummary(results=summary.results, total_seconds=time.monotonic() - start))
            return

    if rc != 0:
        summary.results.append(
            RunResult(step="upgrade", status="success", details=stderr.strip()[:200])
        )
    else:
        upgrade_result = parse_upgrade_output(stdout)
        explicit_names: set[str] = {p.name.split("/")[-1] for p in packages}

        dep_names = {
            pkg.name for pkg in upgrade_result.packages if pkg.name not in explicit_names
        }
        if dep_names:
            _, dep_info_stdout, _ = run_brew("info", "--json=v2", *dep_names, check=False)
            dep_desc_map = parse_info_descriptions(dep_info_stdout)
            desc_map.update(dep_desc_map)

        for pkg in upgrade_result.packages:
            if not pkg.description:
                pkg.description = desc_map.get(pkg.name.split("/")[-1], "")
            if pkg.name in explicit_names:
                for op in packages:
                    if op.name.split("/")[-1] == pkg.name:
                        pkg.package_type = op.package_type
                        break

        show_upgraded(upgrade_result.packages, explicit_names)

        if upgrade_result.packages:
            explicit_upgraded = [p.name for p in upgrade_result.packages if p.name in explicit_names]
            dep_upgraded = [p.name for p in upgrade_result.packages if p.name not in explicit_names]
            detail_str = ", ".join(explicit_upgraded)
            if dep_upgraded:
                detail_str += f" (+ {len(dep_upgraded)} dep{'s' if len(dep_upgraded) != 1 else ''})"
        else:
            detail_str = upgrade_result.summary

        summary.results.append(
            RunResult(step="upgrade", status="success", details=detail_str)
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
