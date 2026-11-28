"""
High-performance 3-stage duplicate file detection engine.
Stage 1: Size grouping -> Stage 2: Chunk/Header hash -> Stage 3: Full SHA-256.
"""

from __future__ import annotations

import hashlib
import os
import threading
import uuid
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


def is_symlink_or_junction(path: Path | str) -> bool:
    """Return True if path is a symlink or Windows directory junction."""
    try:
        p = Path(path)
        if p.is_symlink():
            return True
        if hasattr(p, "is_junction") and p.is_junction():
            return True
        st = os.lstat(str(p))
        # FILE_ATTRIBUTE_REPARSE_POINT = 0x400
        if getattr(st, "st_file_attributes", 0) & 0x0400:
            return True
    except (OSError, ValueError):
        pass
    return False


@dataclass
class DuplicateGroup:
    group_id: str
    file_size: int
    full_hash: str
    files: list[Path] = field(default_factory=list)

    @property
    def original_file(self) -> Optional[Path]:
        """Primary reference file in the duplicate group."""
        return self.files[0] if self.files else None

    @property
    def duplicate_copies(self) -> list[Path]:
        """All files in the group excluding the primary reference."""
        return self.files[1:] if len(self.files) > 1 else []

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


@dataclass
class DuplicateScanResult:
    """Detailed result of duplicate scan with list compatibility."""
    groups: list[DuplicateGroup] = field(default_factory=list)
    errors: list[tuple[str, str]] = field(default_factory=list)
    skipped_symlinks: int = 0
    total_files_scanned: int = 0
    cancelled: bool = False

    def __iter__(self):
        return iter(self.groups)

    def __len__(self) -> int:
        return len(self.groups)

    def __getitem__(self, idx):
        return self.groups[idx]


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


def compute_full_sha256(
    path: Path,
    chunk_size: int = 65536,
    cancel_event: Optional[threading.Event] = None,
) -> str:
    """Compute full streaming SHA-256 hash with optional cancellation."""
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            while chunk := f.read(chunk_size):
                if cancel_event and cancel_event.is_set():
                    return ""
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return ""


class DuplicateFinder:
    """
    Finds exact file duplicates across a directory tree with 3-stage filtering,
    cancellation support, symlink protection, and inaccessible file tracking.
    """

    @classmethod
    def scan_for_duplicates(
        cls,
        root_dir: str | Path,
        min_size_bytes: int = 1,
        progress_callback: Optional[Callable[[str], None]] = None,
        cancel_event: Optional[threading.Event] = None,
    ) -> DuplicateScanResult:
        root = Path(root_dir).resolve()
        if not root.is_dir():
            raise ValueError(f"Invalid directory: {root}")

        scan_result = DuplicateScanResult()

        if progress_callback:
            progress_callback("Stage 1/3: Grouping files by exact byte size...")

        # Stage 1: Size clustering
        size_map: dict[int, list[Path]] = defaultdict(list)
        for dirpath, dirnames, filenames in os.walk(str(root)):
            if cancel_event and cancel_event.is_set():
                scan_result.cancelled = True
                return scan_result

            # Prune hidden, system dirs, and junction/symlink directories
            pruned_dirs = []
            for d in dirnames:
                dp = Path(dirpath) / d
                if d.startswith(".") or d in ("$RECYCLE.BIN", "__pycache__"):
                    continue
                if is_symlink_or_junction(dp):
                    scan_result.skipped_symlinks += 1
                    continue
                pruned_dirs.append(d)
            dirnames[:] = pruned_dirs

            for fname in filenames:
                if cancel_event and cancel_event.is_set():
                    scan_result.cancelled = True
                    return scan_result

                if fname.startswith("."):
                    continue
                p = Path(dirpath) / fname

                if is_symlink_or_junction(p):
                    scan_result.skipped_symlinks += 1
                    continue

                scan_result.total_files_scanned += 1
                try:
                    s = p.stat().st_size
                    if s >= min_size_bytes:
                        size_map[s].append(p)
                except OSError as e:
                    scan_result.errors.append((str(p), str(e)))

        # Discard unique sizes immediately (singletons cannot be duplicates)
        candidate_sizes = {s: paths for s, paths in size_map.items() if len(paths) > 1}
        total_candidates = sum(len(p) for p in candidate_sizes.values())

        if total_candidates == 0 or (cancel_event and cancel_event.is_set()):
            if cancel_event and cancel_event.is_set():
                scan_result.cancelled = True
            return scan_result

        if progress_callback:
            progress_callback(f"Stage 2/3: Filtering {total_candidates} candidate files via chunk hashes...")

        # Stage 2: Chunk hash grouping
        chunk_map: dict[tuple[int, str], list[Path]] = defaultdict(list)
        for size, paths in candidate_sizes.items():
            if cancel_event and cancel_event.is_set():
                scan_result.cancelled = True
                return scan_result
            for p in paths:
                if cancel_event and cancel_event.is_set():
                    scan_result.cancelled = True
                    return scan_result
                try:
                    ch = compute_chunk_hash(p)
                    if ch:
                        chunk_map[(size, ch)].append(p)
                    else:
                        scan_result.errors.append((str(p), "Failed to read file chunks"))
                except OSError as e:
                    scan_result.errors.append((str(p), str(e)))

        candidate_chunks = {k: paths for k, paths in chunk_map.items() if len(paths) > 1}

        if progress_callback:
            progress_callback("Stage 3/3: Full SHA-256 verification on final candidate sets...")

        # Stage 3: Full SHA-256 verification
        exact_groups: dict[tuple[int, str], list[Path]] = defaultdict(list)
        for (size, _), paths in candidate_chunks.items():
            if cancel_event and cancel_event.is_set():
                scan_result.cancelled = True
                return scan_result
            for p in paths:
                if cancel_event and cancel_event.is_set():
                    scan_result.cancelled = True
                    return scan_result
                try:
                    full_sha = compute_full_sha256(p, cancel_event=cancel_event)
                    if full_sha:
                        exact_groups[(size, full_sha)].append(p)
                    elif not (cancel_event and cancel_event.is_set()):
                        scan_result.errors.append((str(p), "Failed to compute full SHA-256"))
                except OSError as e:
                    scan_result.errors.append((str(p), str(e)))

        results: list[DuplicateGroup] = []
        for (size, full_sha), paths in exact_groups.items():
            if len(paths) > 1:
                # Sort paths deterministically: shortest path first, then alphabetically
                sorted_paths = sorted(paths, key=lambda p: (len(str(p)), str(p).lower()))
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
        scan_result.groups = results
        return scan_result

    @classmethod
    def auto_mark_duplicates(cls, groups: list[DuplicateGroup], strategy: SelectionStrategy) -> set[Path]:
        """
        Automatically select duplicate copies across groups according to strategy,
        leaving exactly one original in each group unmarked.
        """
        marked: set[Path] = set()
        for g in groups:
            marked.update(cls.select_removable_files(g, strategy))
        return marked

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
