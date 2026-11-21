"""
Stale files, temporary files, and empty folder detection.
Enforces non-destructive principles: never deletes automatically; provides inspectable suggestions.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from organix.core.taxonomy import format_size


class CleanupCategory(str, Enum):
    TEMP_FILE = "TEMP_FILE"
    EMPTY_FILE = "EMPTY_FILE"
    EMPTY_DIR = "EMPTY_DIR"
    OLD_UNUSED = "OLD_UNUSED"


TEMP_EXTENSIONS = {".tmp", ".bak", ".old", ".crdownload", ".dmp", ".swp"}
TEMP_FILENAMES = {"thumbs.db", "desktop.ini.bak", "ehthumbs.db"}


@dataclass
class CleanupItem:
    path: Path
    category: CleanupCategory
    size: int
    mtime: float
    reason: str

    @property
    def formatted_size(self) -> str:
        return format_size(self.size)

    @property
    def formatted_mtime(self) -> str:
        try:
            return time.strftime("%Y-%m-%d", time.localtime(self.mtime))
        except (ValueError, OSError):
            return "—"


class StaleFileAnalyzer:
    """
    Scans a directory tree for junk, empty files, and empty folders.
    """

    @classmethod
    def scan(
        cls,
        root_dir: str | Path,
        find_temp: bool = True,
        find_empty_files: bool = True,
        find_empty_dirs: bool = True,
        find_old: bool = False,
        old_days_threshold: int = 90,
    ) -> list[CleanupItem]:
        root = Path(root_dir).resolve()
        if not root.is_dir():
            raise ValueError(f"Invalid directory: {root}")

        items: list[CleanupItem] = []
        now = time.time()
        old_seconds = old_days_threshold * 86400

        for dirpath, dirnames, filenames in os.walk(str(root), topdown=False):
            # Skip hidden and system dirs
            if any(part.startswith(".") or part in ("$RECYCLE.BIN", "__pycache__") for part in Path(dirpath).parts):
                continue

            current_dir = Path(dirpath)

            # 1. Check for empty directories
            if find_empty_dirs and current_dir != root:
                try:
                    # An empty dir has no entries left
                    if not any(current_dir.iterdir()):
                        items.append(
                            CleanupItem(
                                path=current_dir,
                                category=CleanupCategory.EMPTY_DIR,
                                size=0,
                                mtime=current_dir.stat().st_mtime,
                                reason="Empty directory with zero files",
                            )
                        )
                except OSError:
                    pass

            # 2. Inspect files in current directory
            for fname in filenames:
                if fname.startswith("."):
                    continue
                p = current_dir / fname
                try:
                    st = p.stat()
                    size = st.st_size
                    mtime = st.st_mtime

                    # A. Empty 0-byte file
                    if find_empty_files and size == 0:
                        items.append(
                            CleanupItem(
                                path=p,
                                category=CleanupCategory.EMPTY_FILE,
                                size=0,
                                mtime=mtime,
                                reason="Zero-byte empty file",
                            )
                        )
                        continue

                    # B. Temporary / cache / junk file
                    ext = p.suffix.lower()
                    lowered_name = fname.lower()
                    if find_temp and (ext in TEMP_EXTENSIONS or lowered_name in TEMP_FILENAMES or fname.startswith("~")):
                        items.append(
                            CleanupItem(
                                path=p,
                                category=CleanupCategory.TEMP_FILE,
                                size=size,
                                mtime=mtime,
                                reason=f"Temporary/Cache file ({ext or fname})",
                            )
                        )
                        continue

                    # C. Old, potentially unused file
                    if find_old and (now - mtime > old_seconds):
                        days_old = int((now - mtime) / 86400)
                        items.append(
                            CleanupItem(
                                path=p,
                                category=CleanupCategory.OLD_UNUSED,
                                size=size,
                                mtime=mtime,
                                reason=f"Not modified in {days_old} days (> {old_days_threshold}d)",
                            )
                        )

                except OSError:
                    pass

        return items
