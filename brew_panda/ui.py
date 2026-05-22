"""Rich display helpers for brew-panda."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from .types import DoctorWarning, OutdatedPackage, RunSummary, UpgradedPackage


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


def show_outdated(packages: list[OutdatedPackage]) -> None:
    """Render outdated packages as a Table inside a Panel."""
    table = Table(title="Outdated Packages")
    table.add_column("Name", style="cyan")
    table.add_column("Type", style="dim", width=6)
    table.add_column("Installed", style="dim")
    table.add_column("Latest", style="green")

    for pkg in packages:
        name = pkg.name
        if pkg.description:
            name = f"{pkg.name} — {pkg.description}"
        type_tag = pkg.package_type[0].upper()  # "F" or "C"
        table.add_row(name, type_tag, pkg.installed_version, pkg.latest_version)

    console = Console()
    console.print(Panel(table, title="Upgrade Available"))


def show_upgraded(packages: list[UpgradedPackage], explicit: set[str]) -> None:
    """Render upgraded packages panel with explicit upgrades and dependencies separated."""
    if not packages:
        return

    table = Table(title="Upgraded Packages")
    table.add_column("Name", style="cyan")
    table.add_column("Type", style="dim", width=6)
    table.add_column("Old Version", style="dim")
    table.add_column("New Version", style="green")

    explicit_pkgs = [p for p in packages if p.name in explicit]
    dep_pkgs = [p for p in packages if p.name not in explicit]

    for pkg in explicit_pkgs:
        name = f"{pkg.name} — {pkg.description}" if pkg.description else pkg.name
        table.add_row(name, pkg.package_type[0].upper(), pkg.old_version, pkg.new_version)

    if explicit_pkgs and dep_pkgs:
        table.add_row("", "", "", "")

    for pkg in dep_pkgs:
        name = f"{pkg.name} — {pkg.description}" if pkg.description else pkg.name
        table.add_row(name, pkg.package_type[0].upper(), pkg.old_version, pkg.new_version, style="dim")

    console = Console()
    console.print(Panel(table, title="Upgrade Complete"))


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
