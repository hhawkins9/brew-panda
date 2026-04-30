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
