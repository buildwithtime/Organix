"""
Automation rules and monitoring profiles.
"""

from __future__ import annotations

import fnmatch
import json
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class AutomationRule:
    rule_id: str
    rule_name: str
    pattern: str  # e.g. "*.pdf", "*.jpg, *.png"
    destination_subfolder: str
    enabled: bool = True

    def matches(self, filename: str) -> bool:
        if not self.enabled:
            return False
        patterns = [p.strip() for p in self.pattern.split(",") if p.strip()]
        return any(fnmatch.fnmatch(filename.lower(), p.lower()) for p in patterns)


@dataclass
class AutomationProfile:
    profile_id: str
    profile_name: str
    watch_folder: Path
    rules: list[AutomationRule] = field(default_factory=list)
    poll_interval_seconds: int = 3
    enabled: bool = False
    auto_execute: bool = False  # Explicit authorization flag

    def to_dict(self) -> dict:
        d = asdict(self)
        d["watch_folder"] = str(self.watch_folder)
        return d

    @classmethod
    def from_dict(cls, data: dict) -> AutomationProfile:
        rules = [
            AutomationRule(**r) if isinstance(r, dict) else r
            for r in data.get("rules", [])
        ]
        return cls(
            profile_id=data.get("profile_id", f"prof-{uuid.uuid4().hex[:6]}"),
            profile_name=data.get("profile_name", "Default Profile"),
            watch_folder=Path(data.get("watch_folder", ".")),
            rules=rules,
            poll_interval_seconds=data.get("poll_interval_seconds", 3),
            enabled=data.get("enabled", False),
            auto_execute=data.get("auto_execute", False),
        )
