"""
Safety utilities: Windows filename sanitization, collision detection, and symlink protection.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

# Characters forbidden in Windows filenames and NTFS/FAT paths:
WINDOWS_FORBIDDEN_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

# Windows reserved device names (CON, PRN, AUX, NUL, COM1-COM9, LPT1-LPT9)
WINDOWS_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def safe_folder_name(name: str, fallback: str = "Unknown") -> str:
    """
    Sanitize a string to be a safe, valid Windows directory name.
    
    Preserves existing legacy behavior while adding protection for:
    - Windows illegal characters (< > : " / \\ | ? * and ASCII controls)
    - Trailing spaces and dots (invalid under Windows Explorer/Win32 APIs)
    - DOS reserved device names (CON, PRN, AUX, NUL, etc.)
    """
    cleaned = WINDOWS_FORBIDDEN_CHARS.sub("_", name)
    cleaned = cleaned.strip(" .")
    
    if not cleaned:
        return fallback

    # Check for reserved device names (case-insensitive)
    stem_check = cleaned.split(".")[0].upper()
    if stem_check in WINDOWS_RESERVED_NAMES:
        cleaned = f"_{cleaned}_"

    return cleaned or fallback


def unique_destination(path: Path) -> Path:
    """
    Avoid overwriting an existing file by appending (1), (2), etc.
    
    Exact preservation of original legacy behavior from file_organizer_v2_2.py.
    """
    if not path.exists():
        return path

    parent = path.parent
    stem = path.stem
    suffix = path.suffix

    number = 1
    while True:
        candidate = parent / f"{stem} ({number}){suffix}"
        if not candidate.exists():
            return candidate
        number += 1


def is_safe_to_traverse(path: Path, follow_symlinks: bool = False) -> bool:
    """
    Verify whether a path can be safely traversed without circular loop
    or unexpected junction traversal risks.
    """
    if not path.exists():
        return False
    if not follow_symlinks and (path.is_symlink() or os.path.islink(path)):
        return False
    return True
