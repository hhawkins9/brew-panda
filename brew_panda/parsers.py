"""Parse raw brew output into structured dataclasses."""

from __future__ import annotations

import json
import re

from .types import DoctorWarning, OutdatedPackage, UpgradedPackage, UpgradeResult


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
        cv = item["current_version"]
        packages.append(
            OutdatedPackage(
                name=item["name"],
                installed_version=installed[0],
                latest_version=cv[0] if isinstance(cv, list) else cv,
                pinned=item.get("pinned", False),
                description="",
                package_type="cask",
            )
        )

    return packages


def parse_info_descriptions(json_output: str) -> dict[str, str]:
    """Parse ``brew info --json=v2`` output into a {name: description} mapping.

    Keys are the bare name after the last '/' so tap-qualified names like
    'anomalyco/tap/opencode' map to 'opencode'. Returns {} on JSONDecodeError.
    """
    try:
        data = json.loads(json_output)
    except json.JSONDecodeError:
        return {}

    result: dict[str, str] = {}
    for item in data.get("formulae", []) + data.get("casks", []):
        # Casks expose a string ``token`` plus a list-valued ``name`` (display
        # names); formulae expose a string ``name``. Prefer the string id.
        name = item.get("token") or item.get("name")
        if isinstance(name, list):
            name = name[0] if name else None
        if not name:
            continue
        short_name = name.split("/")[-1]
        desc = item.get("desc") or ""
        result[short_name] = desc
    return result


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


def parse_upgrade_output(stdout: str) -> UpgradeResult:
    """Parse ``brew upgrade`` stdout into an UpgradeResult.

    summary is a human-readable string like "3 packages upgraded (1 reinstalled)".
    packages is a list of per-package old→new version lines extracted from stdout.
    """
    stripped = stdout.strip()
    if not stripped:
        return UpgradeResult(summary="upgrade completed", packages=[])

    if "Already up to date" in stripped:
        return UpgradeResult(summary="Already up to date", packages=[])

    # Extract per-package version lines: "pkgname  1.2.3 -> 1.2.4"
    pkg_pattern = re.compile(
        r"^(\S+)\s+([\d._][\w._-]*)\s+->\s+([\d._][\w._-]*)$", re.MULTILINE
    )
    packages = [
        UpgradedPackage(name=m.group(1), old_version=m.group(2), new_version=m.group(3))
        for m in pkg_pattern.finditer(stripped)
    ]

    # Build summary string
    match = re.search(
        r"(?:Upgrade\s+complete\.?)\s*"
        r"(?:(\d+)\s+upgraded(?:,\s*(\d+)\s+reinstalled)?(?:,\s*(?:\d+)\s+uninstalled)?(?:,\s*(?:\d+)\s+newly\s+installed)?)",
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
        return UpgradeResult(summary=summary, packages=packages)

    # Fallback: count lines with version patterns
    if packages:
        n = len(packages)
        return UpgradeResult(
            summary=f"{n} package{'s' if n != 1 else ''} upgraded", packages=packages
        )

    return UpgradeResult(summary="upgrade completed", packages=[])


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
        r"Removed\s+(\d+)\s+version(?:s)?,\s*freed\s+([\d,.]+)\s*([GMK])B",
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
