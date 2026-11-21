"""
File taxonomy and category mapping utilities.
"""

from __future__ import annotations

import os
from pathlib import Path


# High-performance taxonomy mapping (lowercase extension with dot -> category)
EXTENSION_TAXONOMY: dict[str, str] = {
    # Images
    ".jpg": "Images", ".jpeg": "Images", ".png": "Images", ".gif": "Images",
    ".bmp": "Images", ".webp": "Images", ".tiff": "Images", ".tif": "Images",
    ".svg": "Images", ".ico": "Images", ".heic": "Images", ".raw": "Images",
    ".cr2": "Images", ".nef": "Images", ".psd": "Images", ".ai": "Images",

    # Videos
    ".mp4": "Videos", ".mkv": "Videos", ".avi": "Videos", ".mov": "Videos",
    ".wmv": "Videos", ".flv": "Videos", ".webm": "Videos", ".m4v": "Videos",
    ".3gp": "Videos", ".ts": "Videos", ".mpg": "Videos", ".mpeg": "Videos",

    # Audio
    ".mp3": "Audio", ".wav": "Audio", ".aac": "Audio", ".flac": "Audio",
    ".ogg": "Audio", ".m4a": "Audio", ".wma": "Audio", ".opus": "Audio",
    ".mid": "Audio", ".midi": "Audio",

    # Documents
    ".pdf": "Documents", ".docx": "Documents", ".doc": "Documents",
    ".xlsx": "Documents", ".xls": "Documents", ".pptx": "Documents",
    ".ppt": "Documents", ".txt": "Documents", ".rtf": "Documents",
    ".csv": "Documents", ".odt": "Documents", ".ods": "Documents",
    ".odp": "Documents", ".epub": "Documents", ".md": "Documents",

    # Archives
    ".zip": "Archives", ".rar": "Archives", ".7z": "Archives",
    ".tar": "Archives", ".gz": "Archives", ".bz2": "Archives",
    ".xz": "Archives", ".iso": "Archives", ".tgz": "Archives",

    # Code & Data
    ".py": "Code & Data", ".js": "Code & Data", ".jsx": "Code & Data",
    ".ts": "Code & Data", ".tsx": "Code & Data", ".html": "Code & Data",
    ".css": "Code & Data", ".json": "Code & Data", ".xml": "Code & Data",
    ".yaml": "Code & Data", ".yml": "Code & Data", ".sql": "Code & Data",
    ".c": "Code & Data", ".cpp": "Code & Data", ".h": "Code & Data",
    ".hpp": "Code & Data", ".java": "Code & Data", ".go": "Code & Data",
    ".rs": "Code & Data", ".cs": "Code & Data", ".php": "Code & Data",
    ".sh": "Code & Data", ".bat": "Code & Data", ".ps1": "Code & Data",

    # Executables & Binaries
    ".exe": "Executables", ".msi": "Executables", ".dll": "Executables",
    ".sys": "Executables", ".bin": "Executables", ".apk": "Executables",

    # System & Temp
    ".tmp": "System & Temp", ".log": "System & Temp", ".bak": "System & Temp",
    ".old": "System & Temp", ".chk": "System & Temp", ".crdownload": "System & Temp",
    ".swp": "System & Temp",
}

# Hex color palette for category visualizations
CATEGORY_COLORS: dict[str, str] = {
    "Images": "#4CAF50",          # Green
    "Videos": "#E91E63",          # Pink / Rose
    "Audio": "#9C27B0",           # Purple
    "Documents": "#2196F3",       # Blue
    "Archives": "#FF9800",        # Orange
    "Code & Data": "#00BCD4",     # Cyan
    "Executables": "#F44336",     # Red
    "System & Temp": "#795548",   # Brown
    "Other": "#9E9E9E",           # Grey
}


def categorize_extension(ext: str) -> str:
    """Classify a file extension into a standardized category."""
    lowered = ext.lower()
    if not lowered.startswith(".") and lowered:
        lowered = "." + lowered
    return EXTENSION_TAXONOMY.get(lowered, "Other")


def categorize_file(path_or_name: str | Path) -> str:
    """Classify a file path or filename into a standardized category."""
    p = Path(path_or_name)
    return categorize_extension(p.suffix)


def format_size(size_bytes: int) -> str:
    """Format bytes into human-readable binary units (KB, MB, GB, TB)."""
    if size_bytes < 0:
        return "0 B"
    if size_bytes < 1024:
        return f"{size_bytes} B"

    units = ("KB", "MB", "GB", "TB", "PB")
    value = float(size_bytes)
    for unit in units:
        value /= 1024.0
        if value < 1024.0 or unit == units[-1]:
            return f"{value:.2f} {unit}"

    return f"{value:.2f} PB"
