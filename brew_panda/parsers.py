"""Parse raw brew output into structured dataclasses."""

from __future__ import annotations

import json

from .types import DoctorWarning, OutdatedPackage


def parse_outdated_json(json_output: str) -> list[OutdatedPackage]:
    """Parse ``brew outdated --json=v2`` output into a list of OutdatedPackage."""
    data = json.loads(json_output)
    packages: list[OutdatedPackage] = []

    for item in data.get("formulae", []):
        packages.append(
            OutdatedPackage(
                name=item["name"],
                installed_version=item["installed_versions"][0],
                latest_version=item["current_version"],
                pinned=item.get("pinned", False),
            )
        )

    for item in data.get("casks", []):
        packages.append(
            OutdatedPackage(
                name=item["name"],
                installed_version=item["installed_versions"][0],
                latest_version=item["current_version"],
                pinned=item.get("pinned", False),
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
