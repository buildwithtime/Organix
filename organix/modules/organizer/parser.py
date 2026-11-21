"""
Creator filename parsing and display formatting.

Extracted and refactored from legacy reference implementation (file_organizer_v2_2.py).
Pure domain logic: completely decoupled from UI and disk I/O.
"""

from __future__ import annotations

import re
from pathlib import Path
from organix.core.safety import safe_folder_name


# Common surname endings help format concatenated lowercase handles such as
# "aashritamalhotra" as "Aashrita Malhotra". Preserved from legacy reference.
COMMON_SURNAME_ENDINGS: tuple[str, ...] = (
    "malhotra", "chopra", "kapoor", "khanna", "mehra", "panwar",
    "sharma", "verma", "varma", "gupta", "agarwal", "aggarwal",
    "singh", "kumar", "yadav", "chauhan", "rajput", "saxena",
    "srivastava", "mishra", "tiwari", "tripathi", "joshi", "rawat",
    "rana", "thakur", "arora", "bhatia", "sethi", "kohli",
    "desai", "patel", "shah", "reddy", "nair", "iyer", "menon",
)


def creator_name(filename: str) -> str:
    """
    Extract the creator portion of a filename.

    The creator name ends immediately before a date marker such as
    _2026-10-19_ or a 10-digit ID marker such as _1734567890.
    Underscores inside creator names are preserved.
    """
    stem = Path(filename).stem

    date_match = re.search(r"_\d{4}-\d{2}-\d{2}(?=_|$)", stem)
    if date_match:
        name = stem[:date_match.start()]
    else:
        id_match = re.search(r"_\d{10}(?=_|$)", stem)
        name = stem[:id_match.start()] if id_match else stem

    # Keep normal creator handles intact; remove only surrounding spaces/dots/underscores.
    return name.strip(" ._") or "Unknown"


def display_creator_name(raw_name: str, surname_endings: tuple[str, ...] = COMMON_SURNAME_ENDINGS) -> str:
    """
    Convert a creator handle into a readable folder/display name.
    
    Handles:
    - Delimiter-separated words (e.g. 'manya_arora24', 'kashish.021')
    - CamelCase boundaries (e.g. 'JohnSmith')
    - Lowercase concatenated names with known surname suffixes (e.g. 'aashritamalhotra')
    - Numerical segments
    """
    value = raw_name.strip(" ._")
    if not value:
        return "Unknown"

    # Separators and camel case provide reliable word boundaries.
    parts = [part for part in re.split(r"[._\-\s]+", value) if part]
    if len(parts) == 1:
        camel_parts = re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?=[A-Z][a-z]|\b)|\d+", value)
        if len(camel_parts) > 1:
            parts = camel_parts

    # Lowercase concatenated handles have no explicit word boundary.
    # Split a recognized surname suffix from the preceding given name.
    if len(parts) == 1 and parts[0].isalpha():
        lowered = parts[0].lower()
        for surname in sorted(surname_endings, key=len, reverse=True):
            if lowered.endswith(surname) and len(lowered) > len(surname) + 1:
                parts = [lowered[:-len(surname)], surname]
                break

    formatted = []
    for part in parts:
        if part.isdigit():
            formatted.append(part)
        else:
            formatted.append(part[:1].upper() + part[1:].lower())
    return " ".join(formatted) or "Unknown"


__all__ = [
    "COMMON_SURNAME_ENDINGS",
    "creator_name",
    "display_creator_name",
    "safe_folder_name",
]
