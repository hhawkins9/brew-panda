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


def finish_step(progress: Progress, task_id: int, description: str, success: bool) -> None:
    """Replace spinner with clean status and stop progress cleanly."""
    symbol = "[green]✓[/green]" if success else "[red]✗[/red]"
    progress.update(task_id, completed=True, description=f"{description} {symbol}")
    progress.stop()


def show_outdated(
    packages: list[OutdatedPackage],
    failed: set[str] | None = None,
    dep_upgrades: list[str] | None = None,
) -> None:
    """Render outdated packages as a Table inside a Panel.

    When ``failed``/``dep_upgrades`` are provided (post-upgrade call), adds a
    Result column and re-renders as "Upgrade Complete" with an optional dep
    footnote.
    """
    annotating = failed is not None or dep_upgrades is not None
    title = "Upgrade Complete" if annotating else "Upgrade Available"
    table_title = "Upgraded Packages" if annotating else "Outdated Packages"

    table = Table(title=table_title)
    table.add_column("Name", style="cyan")
    table.add_column("Type", style="dim", width=6)
    if annotating:
        table.add_column("Old Version", style="dim")
        table.add_column("New Version", style="green")
        table.add_column("Result")
    else:
        table.add_column("Installed", style="dim")
        table.add_column("Latest", style="green")

    for pkg in packages:
        name = pkg.name
        if pkg.description:
            name = f"{pkg.name} — {pkg.description}"
        type_tag = pkg.package_type[0].upper()
        if annotating:
            if failed and pkg.name in failed:
                result = "[red]✗ failed[/red]"
            else:
                result = "[green]✓[/green]"
            table.add_row(name, type_tag, pkg.installed_version, pkg.latest_version, result)
        else:
            table.add_row(name, type_tag, pkg.installed_version, pkg.latest_version)

    console = Console()
    console.print(Panel(table, title=title))

    if dep_upgrades:
        console.print(f"[dim]Also upgraded: {', '.join(dep_upgrades)}[/dim]")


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

    console = Console()
    console.print(Panel(table, subtitle=f"Run complete ({summary.total_seconds:.1f}s)"))
