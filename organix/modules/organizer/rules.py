"""
Smart File Organizer Rules and Plan Models.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class OrganizationPlanItem:
    """A planned single-file movement."""
    source: Path
    destination: Path
    creator_display: str
    group_size: int

    @property
    def source_name(self) -> str:
        return self.source.name

    @property
    def destination_folder(self) -> str:
        return str(self.destination.parent)


@dataclass
class OrganizationPlan:
    """The complete dry-run plan generated before any disk movement."""
    target_folder: Path
    threshold: int
    items: list[OrganizationPlanItem] = field(default_factory=list)
    total_files_scanned: int = 0
    total_groups_found: int = 0
    qualifying_groups_count: int = 0

    @property
    def is_empty(self) -> bool:
        return len(self.items) == 0

    @property
    def planned_count(self) -> int:
        return len(self.items)


def parse_extensions_filter(raw_filter: str) -> set[str]:
    """
    Parse a comma/semicolon/space-separated string of extensions into a normalized set.
    Example: 'jpg, png, mp4' -> {'.jpg', '.png', '.mp4'}
    """
    raw = raw_filter.strip().lower()
    if not raw:
        return set()

    values = re.split(r"[,;\s]+", raw)
    return {
        val if val.startswith(".") else "." + val
        for val in values if val
    }
