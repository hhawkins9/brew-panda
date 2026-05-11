"""Parse raw brew output into structured dataclasses."""

from __future__ import annotations

import json

from .types import DoctorWarning, OutdatedPackage


def parse_outdated_json(json_output: str) -> list[OutdatedPackage]:
    """Parse ``brew outdated --json=v2`` output into a list of OutdatedPackage.

    Skips entries missing required fields or with empty installed_versions.
    Returns an empty list on JSON decode errors instead of crashing.
    """
    try:
        data = json.loads(json_output)
    except json.JSONDecodeError:
        print("[yellow]Warning: failed to parse outdated JSON output.[/]")
        return []

    packages: list[OutdatedPackage] = []
    required_keys = ("name", "installed_versions", "current_version")

    for item in data.get("formulae", []):
        if not all(k in item for k in required_keys):
            continue
        installed = item.get("installed_versions") or []
        if not installed:
            continue
        packages.append(
            OutdatedPackage(
                name=item["name"],
                installed_version=installed[0],
                latest_version=item["current_version"],
                pinned=item.get("pinned", False),
                description=item.get("desc", ""),
                package_type="formula",
            )
        )

    for item in data.get("casks", []):
        if not all(k in item for k in required_keys):
            continue
        installed = item.get("installed_versions") or []
        if not installed:
            continue
        packages.append(
            OutdatedPackage(
                name=item["name"],
                installed_version=installed[0],
                latest_version=item["current_version"],
                pinned=item.get("pinned", False),
                description="",
                package_type="cask",
            )
        )

    return packages


def parse_doctor(raw_text: str) -> list[DoctorWarning]:
    """Parse ``brew doctor`` output into a list of DoctorWarning.

    Handles the standard brew doctor format where warnings/errors/notes
    are prefixed with "Error:", "Warning:", or "Note:" on their own line,
    followed by indented detail lines.
    """
    warnings: list[DoctorWarning] = []
    current_severity: str | None = None
    current_lines: list[str] = []

    for line in raw_text.splitlines():
        if line.startswith("Error:"):
            _flush(warnings, current_severity, current_lines)
            current_severity = "error"
            current_lines = [line.removeprefix("Error:").lstrip()]
        elif line.startswith("Warning:"):
            _flush(warnings, current_severity, current_lines)
            current_severity = "warning"
            current_lines = [line.removeprefix("Warning:").lstrip()]
        elif line.startswith("Note:") or line.startswith("HOMEBREW_DOCTOR_NOTE:"):
            _flush(warnings, current_severity, current_lines)
            current_severity = "note"
            stripped = line.removeprefix("HOMEBREW_DOCTOR_NOTE:").removeprefix("Note:").lstrip()
            current_lines = [stripped]
        elif current_severity is not None and (line.startswith("  ") or line.startswith("\t")):
            current_lines.append(line.strip())

    _flush(warnings, current_severity, current_lines)
    return warnings


def _flush(
    warnings: list[DoctorWarning],
    severity: str | None,
    lines: list[str],
) -> None:
    if severity is not None and lines:
        warnings.append(DoctorWarning(severity=severity, message="\n".join(lines)))


import re
from dataclasses import dataclass, field


@dataclass
class UpgradeResult:
    summary: str
    failed: list[str] = field(default_factory=list)
    # All package names brew reported upgrading; pipeline subtracts known
    # outdated names to isolate dep upgrades.
    upgraded_names: list[str] = field(default_factory=list)


def parse_upgrade_output(stdout: str) -> UpgradeResult:
    """Parse ``brew upgrade`` stdout into an UpgradeResult.

    ``summary`` is a human-readable string like "3 packages upgraded".
    ``failed`` lists packages that errored (exit 0 partial failures).
    ``upgraded_names`` lists all packages brew reported upgrading — caller
    subtracts the known outdated list to find dep upgrades.

    NOTE: upgraded_names relies on "==> Upgrading <pkg>" lines in brew's
    stdout, which is undocumented and may change across Homebrew versions.
    If the pattern doesn't match, upgraded_names is empty (silent degradation).
    """
    stripped = stdout.strip()

    failed = [
        m.group(1)
        for line in stripped.splitlines()
        if (m := re.match(r"^Error:\s+(\S+)\s+not upgraded", line))
    ]

    # See concern in plan: this pattern is undocumented and may not always match.
    upgraded_names = re.findall(r"^==> Upgrading (\S+)", stripped, re.MULTILINE)

    if not stripped:
        return UpgradeResult(summary="upgrade completed", failed=failed, upgraded_names=upgraded_names)

    if "Already up to date" in stripped:
        return UpgradeResult(summary="Already up to date", failed=failed, upgraded_names=upgraded_names)

    match = re.search(
        r"(?:Upgrade\s+complete\.?)\s*"
        r"(?:(\d+)\s+upgraded(?:,\s*(\d+)\s+reinstalled)?(?:,\s*(\d+)\s+uninstalled)?(?:,\s*(\d+)\s+newly\s+installed)?)",
        stripped,
    )
    if match:
        upgraded = int(match.group(1))
        parts = [f"{upgraded} package{'s' if upgraded != 1 else ''} upgraded"]
        if match.group(2):
            reinstalled = int(match.group(2))
            if reinstalled:
                parts.append(f"{reinstalled} reinstalled")
        summary = f"{parts[0]} ({', '.join(parts[1:])})" if len(parts) > 1 else parts[0]
        return UpgradeResult(summary=summary, failed=failed, upgraded_names=upgraded_names)

    version_lines = re.findall(r"\S+\s+\d[\d.]*\.\d+.*->", stripped)
    if version_lines:
        n = len(version_lines)
        summary = f"{n} package{'s' if n != 1 else ''} upgraded"
        return UpgradeResult(summary=summary, failed=failed, upgraded_names=upgraded_names)

    return UpgradeResult(summary="upgrade completed", failed=failed, upgraded_names=upgraded_names)


def parse_cleanup_output(stdout: str) -> str:
    """Parse ``brew cleanup`` stdout into a human-readable summary string.

    Returns strings like "freed 8.5GB (3 versions)", "removed 2 cached files",
    or fallbacks like "cleanup completed" for empty/unparseable output.
    """
    stripped = stdout.strip()
    if not stripped:
        return "cleanup completed"

    # Look for summary line: "Removed N version(s), freed X.XX[GMK]B of disk space."
    match = re.search(
        r"Removed\s+(\d+)\s+version(?:s)?,\s*freed\s+([\d.]+)\s*([GMK])B",
        stripped,
    )
    if match:
        count = int(match.group(1))
        size = match.group(2)
        unit = match.group(3)
        return f"freed {size}{unit}B ({count} version{'s' if count != 1 else ''})"

    # Fallback: count "Removing:" lines
    removing_lines = re.findall(r"^Removing:", stripped, re.MULTILINE)
    if removing_lines:
        n = len(removing_lines)
        return f"removed {n} cached file{'s' if n != 1 else ''}"

    return "cleanup completed"


def parse_update_output(stdout: str) -> str:
    """Parse ``brew update`` stdout into a short summary string.

    Returns strings like "Already up to date", "updated 2 taps",
    or fallbacks like "update completed" for empty/unparseable output.
    """
    stripped = stdout.strip()
    if not stripped:
        return "update completed"

    if "Already up to date" in stripped:
        return "Already up to date"

    # Look for "Updated N tap(s)" or "Updated Homebrew from X to Y"
    match = re.search(r"Updated\s+(\d+)\s+tap", stripped)
    if match:
        n = int(match.group(1))
        return f"updated {n} tap{'s' if n != 1 else ''}"

    match = re.search(r"Updated Homebrew from \S+ to \S+", stripped)
    if match:
        return "update completed"

    return "update completed"
