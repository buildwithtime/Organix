"""
Bulk Rename transformation rules.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional


class RenameMode(str, Enum):
    FIND_REPLACE = "FIND_REPLACE"
    PREFIX_SUFFIX = "PREFIX_SUFFIX"
    CHANGE_CASE = "CHANGE_CASE"
    NUMBERING = "NUMBERING"
    DATE_STAMP = "DATE_STAMP"


class CaseMode(str, Enum):
    LOWERCASE = "lowercase"
    UPPERCASE = "UPPERCASE"
    TITLE_CASE = "Title Case"
    CAMEL_CASE = "camelCase"


@dataclass
class RenameRule:
    """Base definition for a renaming transformation rule."""
    mode: RenameMode

    # Find & Replace options
    find_text: str = ""
    replace_text: str = ""
    use_regex: bool = False
    case_sensitive: bool = False

    # Prefix & Suffix options
    prefix: str = ""
    suffix: str = ""

    # Case transformation
    case_mode: CaseMode = CaseMode.LOWERCASE

    # Numbering sequence options
    seq_prefix: str = ""
    seq_suffix: str = ""
    start_index: int = 1
    step: int = 1
    padding: int = 3
    keep_original_name: bool = False

    # Date stamp options
    date_position: str = "prefix"  # "prefix" or "suffix"
    date_format: str = "%Y-%m-%d"


def apply_case_transform(text: str, mode: CaseMode) -> str:
    """Apply designated letter casing to text."""
    if mode == CaseMode.LOWERCASE:
        return text.lower()
    elif mode == CaseMode.UPPERCASE:
        return text.upper()
    elif mode == CaseMode.TITLE_CASE:
        return text.title()
    elif mode == CaseMode.CAMEL_CASE:
        parts = re.split(r"[._\-\s]+", text)
        if not parts:
            return text
        first = parts[0].lower()
        rest = "".join(p[:1].upper() + p[1:].lower() for p in parts[1:])
        return first + rest
    return text


def transform_filename(original_name: str, rules: list[RenameRule], sequence_index: int = 1) -> str:
    """
    Apply a sequence of rules to a filename, preserving its extension.
    """
    p = Path(original_name)
    stem = p.stem
    ext = p.suffix

    for rule in rules:
        if rule.mode == RenameMode.FIND_REPLACE:
            if not rule.find_text:
                continue
            if rule.use_regex:
                flags = 0 if rule.case_sensitive else re.IGNORECASE
                try:
                    stem = re.sub(rule.find_text, rule.replace_text, stem, flags=flags)
                except re.error:
                    pass  # Pass through on invalid regex
            else:
                if rule.case_sensitive:
                    stem = stem.replace(rule.find_text, rule.replace_text)
                else:
                    pattern = re.compile(re.escape(rule.find_text), re.IGNORECASE)
                    stem = pattern.sub(rule.replace_text, stem)

        elif rule.mode == RenameMode.PREFIX_SUFFIX:
            stem = f"{rule.prefix}{stem}{rule.suffix}"

        elif rule.mode == RenameMode.CHANGE_CASE:
            stem = apply_case_transform(stem, rule.case_mode)

        elif rule.mode == RenameMode.NUMBERING:
            current_num = rule.start_index + (sequence_index - 1) * rule.step
            padded_str = str(current_num).zfill(rule.padding)
            if rule.keep_original_name:
                stem = f"{rule.seq_prefix}{stem}_{padded_str}{rule.seq_suffix}"
            else:
                stem = f"{rule.seq_prefix}{padded_str}{rule.seq_suffix}"

        elif rule.mode == RenameMode.DATE_STAMP:
            try:
                date_str = time.strftime(rule.date_format, time.localtime())
            except ValueError:
                date_str = time.strftime("%Y-%m-%d", time.localtime())

            if rule.date_position == "prefix":
                stem = f"{date_str}_{stem}"
            else:
                stem = f"{stem}_{date_str}"

    return f"{stem}{ext}"
