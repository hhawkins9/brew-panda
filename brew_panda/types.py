"""Shared dataclasses for brew-panda."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


@dataclass(slots=True)
class OutdatedPackage:
    name: str
    installed_version: str
    latest_version: str
    pinned: bool = False
    description: str = ""
    package_type: Literal["formula", "cask"] = "formula"


@dataclass(slots=True)
class DoctorWarning:
    severity: Literal["error", "warning", "note"]
    message: str


@dataclass(slots=True)
class RunResult:
    step: str
    status: Literal["success", "warning", "failed"]
    details: str = ""


@dataclass(slots=True)
class RunSummary:
    results: list[RunResult] = field(default_factory=list)
    total_seconds: float = 0.0


@dataclass(slots=True)
class UpgradedPackage:
    name: str
    old_version: str
    new_version: str
    description: str = ""
    package_type: Literal["formula", "cask"] = "formula"


@dataclass(slots=True)
class UpgradeResult:
    summary: str
    packages: list[UpgradedPackage]
