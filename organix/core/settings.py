"""
Persistent application settings and user preferences management.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional


DEFAULT_SETTINGS_PATH = Path(os.environ.get("ORGANIX_DATA_DIR", ".")) / ".organix" / "settings.json"

DEFAULT_EXCLUSIONS = [
    ".git", "__pycache__", "$RECYCLE.BIN", "node_modules",
    ".organix", ".venv", "venv", ".idea", ".vscode"
]


@dataclass
class AppSettings:
    theme: str = "vista"
    default_scan_depth: str = "Unlimited"
    default_creator_threshold: int = 5
    exclusions: list[str] = field(default_factory=lambda: list(DEFAULT_EXCLUSIONS))
    cleanup_age_threshold_days: int = 90
    confirm_before_move: bool = True
    confirm_before_recycle: bool = True
    auto_resolve_collision: bool = True
    history_retention_days: int = 180
    custom_surnames: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> AppSettings:
        valid_keys = cls.__dataclass_fields__.keys()
        filtered = {k: v for k, v in data.items() if k in valid_keys}
        return cls(**filtered)

    @classmethod
    def load(cls, config_path: Optional[Path | str] = None) -> AppSettings:
        path = Path(config_path or DEFAULT_SETTINGS_PATH).resolve()
        if not path.is_file():
            return cls()
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return cls.from_dict(data)
        except Exception:
            return cls()

    def save(self, config_path: Optional[Path | str] = None) -> Path:
        path = Path(config_path or DEFAULT_SETTINGS_PATH).resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)
        return path
