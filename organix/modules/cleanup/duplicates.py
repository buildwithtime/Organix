"""
High-performance 3-stage duplicate file detection engine.
Stage 1: Size grouping -> Stage 2: Chunk/Header hash -> Stage 3: Full SHA-256.
"""

from __future__ import annotations

import hashlib
import os
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable, Optional

from organix.core.taxonomy import format_size


class SelectionStrategy(str, Enum):
    KEEP_NEWEST = "KEEP_NEWEST"
    KEEP_OLDEST = "KEEP_OLDEST"
    KEEP_SHORTEST_PATH = "KEEP_SHORTEST_PATH"


@dataclass
class DuplicateGroup:
    group_id: str
    file_size: int
    full_hash: str
    files: list[Path] = field(default_factory=list)

    @property
    def duplicate_count(self) -> int:
        return max(0, len(self.files) - 1)

    @property
    def recoverable_bytes(self) -> int:
        return self.duplicate_count * self.file_size

    @property
    def formatted_size(self) -> str:
        return format_size(self.file_size)

    @property
    def formatted_recoverable(self) -> str:
        return format_size(self.recoverable_bytes)


def compute_chunk_hash(path: Path, chunk_size: int = 16384) -> str:
    """Read first and last chunk of file for rapid candidate filtering."""
    h = hashlib.blake2b(digest_size=16)
    try:
        with open(path, "rb") as f:
            head = f.read(chunk_size)
            h.update(head)
            # If large enough, also hash tail
            try:
                f.seek(-chunk_size, os.SEEK_END)
                tail = f.read(chunk_size)
                h.update(tail)
            except (OSError, ValueError):
                pass
        return h.hexdigest()
    except OSError:
        return ""


def compute_full_sha256(path: Path) -> str:
    """Compute full streaming SHA-256 hash."""
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            while chunk := f.read(65536):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return ""


class DuplicateFinder:
    """
    Finds exact file duplicates across a directory tree.
    """

    @classmethod
    def scan_for_duplicates(
        cls,
        root_dir: str | Path,
        min_size_bytes: int = 1,
        progress_callback: Optional[Callable[[str], None]] = None,
    ) -> list[DuplicateGroup]:
        root = Path(root_dir).resolve()
        if not root.is_dir():
            raise ValueError(f"Invalid directory: {root}")

        if progress_callback:
            progress_callback("Stage 1/3: Grouping files by exact byte size...")

        # Stage 1: Size clustering
        size_map: dict[int, list[Path]] = defaultdict(list)
        for dirpath, dirnames, filenames in os.walk(str(root)):
            # Skip hidden and system dirs
            dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in ("$RECYCLE.BIN", "__pycache__")]
            for fname in filenames:
                if fname.startswith("."):
                    continue
                p = Path(dirpath) / fname
                try:
                    s = p.stat().st_size
                    if s >= min_size_bytes:
                        size_map[s].append(p)
                except OSError:
                    pass

        # Discard unique sizes immediately (singletons cannot be duplicates)
        candidate_sizes = {s: paths for s, paths in size_map.items() if len(paths) > 1}
        total_candidates = sum(len(p) for p in candidate_sizes.values())

        if total_candidates == 0:
            return []

        if progress_callback:
            progress_callback(f"Stage 2/3: Filtering {total_candidates} candidate files via chunk hashes...")

        # Stage 2: Chunk hash grouping
        chunk_map: dict[tuple[int, str], list[Path]] = defaultdict(list)
        for size, paths in candidate_sizes.items():
            for p in paths:
                ch = compute_chunk_hash(p)
                if ch:
                    chunk_map[(size, ch)].append(p)

        candidate_chunks = {k: paths for k, paths in chunk_map.items() if len(paths) > 1}

        if progress_callback:
            progress_callback(f"Stage 3/3: Full SHA-256 verification on final candidate sets...")

        # Stage 3: Full SHA-256 verification
        exact_groups: dict[tuple[int, str], list[Path]] = defaultdict(list)
        for (size, _), paths in candidate_chunks.items():
            for p in paths:
                full_sha = compute_full_sha256(p)
                if full_sha:
                    exact_groups[(size, full_sha)].append(p)

        results: list[DuplicateGroup] = []
        import uuid
        for (size, full_sha), paths in exact_groups.items():
            if len(paths) > 1:
                # Sort paths deterministically
                sorted_paths = sorted(paths, key=lambda p: str(p).lower())
                results.append(
                    DuplicateGroup(
                        group_id=f"dup-{uuid.uuid4().hex[:8]}",
                        file_size=size,
                        full_hash=full_sha,
                        files=sorted_paths,
                    )
                )

        # Sort groups by recoverable space descending
        results.sort(key=lambda g: g.recoverable_bytes, reverse=True)
        return results

    @staticmethod
    def select_removable_files(group: DuplicateGroup, strategy: SelectionStrategy) -> list[Path]:
        """
        Choose which duplicate files to mark for removal, preserving exactly ONE original.
        """
        if len(group.files) <= 1:
            return []

        files_with_stats: list[tuple[Path, float, int]] = []
        for f in group.files:
            try:
                st = f.stat()
                files_with_stats.append((f, st.st_mtime, len(str(f))))
            except OSError:
                files_with_stats.append((f, 0.0, len(str(f))))

        if strategy == SelectionStrategy.KEEP_NEWEST:
            # File with latest mtime is kept
            kept = max(files_with_stats, key=lambda x: x[1])[0]
        elif strategy == SelectionStrategy.KEEP_OLDEST:
            # File with earliest mtime is kept
            kept = min(files_with_stats, key=lambda x: x[1])[0]
        elif strategy == SelectionStrategy.KEEP_SHORTEST_PATH:
            # File with shortest path length is kept
            kept = min(files_with_stats, key=lambda x: x[2])[0]
        else:
            kept = files_with_stats[0][0]

        return [f for f in group.files if f != kept]
