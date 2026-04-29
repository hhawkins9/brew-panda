"""Rich display helpers for brew-panda."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from .types import DoctorWarning, OutdatedPackage, RunSummary


def create_progress() -> Progress:
    """Create a configured Rich Progress instance."""
    return Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        expand=True,
    )


def show_outdated(packages: list[OutdatedPackage]) -> None:
    """Render outdated packages as a Table inside a Panel."""
    table = Table(title="Outdated Packages")
    table.add_column("Name", style="cyan")
    table.add_column("Installed", style="dim")
    table.add_column("Latest", style="green")

    for pkg in packages:
        table.add_row(pkg.name, pkg.installed_version, pkg.latest_version)

    console = Console()
    console.print(Panel(table, title="Upgrade Available"))


def show_doctor(warnings: list[DoctorWarning]) -> None:
    """Render doctor warnings grouped by severity."""
    table = Table(title="Brew Doctor Results")
    table.add_column("Severity", style="bold")
    table.add_column("Message")

    for w in warnings:
        if w.severity == "error":
            sev_style = "red bold"
        elif w.severity == "warning":
            sev_style = "yellow bold"
        else:
            sev_style = "dim"
        table.add_row(w.severity, w.message, style=sev_style)

    console = Console()
    console.print(Panel(table, title="Doctor Warnings"))


def print_summary(summary: RunSummary) -> None:
    """Print the final summary panel (stays in scrollback)."""
    table = Table(title="Run Summary")
    table.add_column("Step", style="cyan")
    table.add_column("Status")
    table.add_column("Details")

    status_map = {
        "success": "[green]✓[/green]",
        "warning": "[yellow]⚠[/yellow]",
        "failed": "[red]✗[/red]",
    }

    for r in summary.results:
        emoji = status_map.get(r.status, r.status)
        table.add_row(r.step, emoji, r.details)

    table.add_row("", "", f"Total time: {summary.total_seconds:.1f}s")

    console = Console()
    console.print(Panel(table))
