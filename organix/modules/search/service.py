"""
Local file search engine: Evaluates multidimensional queries (filename, regex, size, category, date).
"""

from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from organix.core.scanner import ScannedFile
from organix.core.taxonomy import categorize_extension, format_size


@dataclass
class SearchQuery:
    text: str = ""
    use_regex: bool = False
    case_sensitive: bool = False
    extensions: set[str] = field(default_factory=set)
    categories: set[str] = field(default_factory=set)
    min_size_bytes: Optional[int] = None
    max_size_bytes: Optional[int] = None
    modified_after: Optional[float] = None
    modified_before: Optional[float] = None


@dataclass
class SearchResultItem:
    path: Path
    name: str
    size: int
    mtime: float
    category: str
    extension: str

    @property
    def formatted_size(self) -> str:
        return format_size(self.size)

    @property
    def formatted_mtime(self) -> str:
        try:
            return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.mtime))
        except (ValueError, OSError):
            return "—"


class SearchEngine:
    """
    Evaluates multi-attribute file queries against directories or cached scans.
    """

    @classmethod
    def matches(cls, name: str, size: int, mtime: float, ext: str, cat: str, query: SearchQuery) -> bool:
        # 1. Text / Regex matching on name
        if query.text:
            if query.use_regex:
                flags = 0 if query.case_sensitive else re.IGNORECASE
                try:
                    if not re.search(query.text, name, flags=flags):
                        return False
                except re.error:
                    return False
            else:
                if query.case_sensitive:
                    if query.text not in name:
                        return False
                else:
                    if query.text.lower() not in name.lower():
                        return False

        # 2. Extensions filter
        if query.extensions:
            lowered_ext = ext.lower()
            if not any(lowered_ext == e.lower() or lowered_ext == "." + e.lower() for e in query.extensions):
                return False

        # 3. Category filter
        if query.categories and cat not in query.categories:
            return False

        # 4. Size bounds
        if query.min_size_bytes is not None and size < query.min_size_bytes:
            return False
        if query.max_size_bytes is not None and size > query.max_size_bytes:
            return False

        # 5. Date bounds
        if query.modified_after is not None and mtime < query.modified_after:
            return False
        if query.modified_before is not None and mtime > query.modified_before:
            return False

        return True

    @classmethod
    def search_directory(
        cls,
        root_dir: str | Path,
        query: SearchQuery,
        max_results: int = 1000,
        progress_callback: Optional[Callable[[int, str], None]] = None,
    ) -> list[SearchResultItem]:
        root = Path(root_dir).resolve()
        if not root.is_dir():
            raise ValueError(f"Directory not found: {root}")

        results: list[SearchResultItem] = []
        count = 0

        for dirpath, dirnames, filenames in os.walk(str(root)):
            # Skip hidden and system folders
            dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in ("$RECYCLE.BIN", "__pycache__")]

            for fname in filenames:
                if fname.startswith("."):
                    continue

                full_p = Path(dirpath) / fname
                try:
                    st = full_p.stat()
                    size = st.st_size
                    mtime = st.st_mtime
                    ext = full_p.suffix.lower()
                    cat = categorize_extension(ext)

                    if cls.matches(fname, size, mtime, ext, cat, query):
                        results.append(
                            SearchResultItem(
                                path=full_p,
                                name=fname,
                                size=size,
                                mtime=mtime,
                                category=cat,
                                extension=ext or "[no ext]",
                            )
                        )
                        if len(results) >= max_results:
                            return results

                except OSError:
                    pass

                count += 1
                if progress_callback and count % 50 == 0:
                    progress_callback(count, str(full_p))

        return results

    @classmethod
    def search_cached_items(cls, items: list[ScannedFile], query: SearchQuery) -> list[SearchResultItem]:
        results: list[SearchResultItem] = []
        for it in items:
            if cls.matches(it.name, it.size, it.mtime, it.extension, it.category, query):
                results.append(
                    SearchResultItem(
                        path=it.path,
                        name=it.name,
                        size=it.size,
                        mtime=it.mtime,
                        category=it.category,
                        extension=it.extension,
                    )
                )
        return results
