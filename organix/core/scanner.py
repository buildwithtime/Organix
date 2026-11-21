"""
High-performance non-blocking filesystem scanner using os.scandir.
Includes symlink loop prevention, permission tolerance, and heapq Top-N aggregation.
"""

from __future__ import annotations

import heapq
import os
import threading
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Generator, Optional

from organix.core.taxonomy import categorize_extension, format_size


@dataclass(slots=True)
class ScannedFile:
    """Lightweight metadata descriptor for a scanned file."""
    path: Path
    name: str
    size: int
    mtime: float
    extension: str
    category: str

    @property
    def formatted_size(self) -> str:
        return format_size(self.size)

    @property
    def formatted_mtime(self) -> str:
        try:
            return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.mtime))
        except (ValueError, OSError):
            return "Unknown"


@dataclass
class ScanResult:
    """Comprehensive summary and metrics compiled from a scan operation."""
    root_path: Path
    total_files: int = 0
    total_dirs: int = 0
    total_bytes: int = 0
    symlinks_skipped: int = 0
    errors_count: int = 0
    elapsed_seconds: float = 0.0
    completed: bool = False
    cancelled: bool = False

    # Breakdown metrics
    category_counts: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    category_bytes: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    extension_counts: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    extension_bytes: dict[str, int] = field(default_factory=lambda: defaultdict(int))

    # Top-N largest files
    largest_files: list[ScannedFile] = field(default_factory=list)

    # Encountered errors: list of (path_str, error_message)
    errors: list[tuple[str, str]] = field(default_factory=list)

    @property
    def formatted_total_size(self) -> str:
        return format_size(self.total_bytes)

    @property
    def scan_speed_files_per_sec(self) -> float:
        if self.elapsed_seconds > 0:
            return round(self.total_files / self.elapsed_seconds, 1)
        return float(self.total_files)


class StorageScanner:
    """
    Non-blocking, recursive directory scanner.
    
    Features:
    - Native Win32 FindFirstFileW speed via os.scandir.
    - Symlink / junction point recursion prevention.
    - Heapq-based memory-bounded Top-N largest file detection.
    - Graceful permission and OS error handling without aborting.
    - Thread-safe cooperative cancellation via threading.Event.
    - Periodic progress reporting callback.
    """

    def __init__(
        self,
        top_n: int = 50,
        follow_symlinks: bool = False,
        max_depth: Optional[int] = None,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        cancel_event: Optional[threading.Event] = None,
    ):
        self.top_n = max(1, top_n)
        self.follow_symlinks = follow_symlinks
        self.max_depth = max_depth
        self.progress_callback = progress_callback
        self.cancel_event = cancel_event or threading.Event()

    def scan(self, target_directory: str | Path) -> ScanResult:
        """
        Execute the directory scan and compile full statistics.
        """
        start_time = time.perf_counter()
        root = Path(target_directory).resolve()

        result = ScanResult(root_path=root)
        if not root.exists() or not root.is_dir():
            result.errors.append((str(root), "Directory does not exist or is not a folder."))
            result.errors_count = 1
            result.completed = False
            return result

        # Min-heap to maintain Top-N largest files: tuples of (size, counter, ScannedFile)
        # Counter ensures deterministic ordering without comparing ScannedFile instances.
        heap: list[tuple[int, int, ScannedFile]] = []
        file_counter = 0

        # Loop protection: track visited directory identity
        visited_dirs: set[str] = set()

        last_progress_report = time.perf_counter()

        def _traverse(current_dir: str, current_depth: int) -> None:
            nonlocal file_counter, last_progress_report

            if self.cancel_event.is_set():
                return

            if self.max_depth is not None and current_depth > self.max_depth:
                return

            # Avoid cycle loops via resolved path string
            try:
                real_dir = os.path.realpath(current_dir)
            except OSError:
                real_dir = current_dir

            if real_dir in visited_dirs:
                return
            visited_dirs.add(real_dir)

            try:
                with os.scandir(current_dir) as iterator:
                    subdirectories: list[str] = []
                    for entry in iterator:
                        if self.cancel_event.is_set():
                            return

                        try:
                            is_symlink = entry.is_symlink()
                            if is_symlink and not self.follow_symlinks:
                                result.symlinks_skipped += 1
                                continue

                            if entry.is_file(follow_symlinks=self.follow_symlinks):
                                stat_res = entry.stat(follow_symlinks=self.follow_symlinks)
                                size = stat_res.st_size
                                mtime = stat_res.st_mtime
                                name = entry.name
                                ext = os.path.splitext(name)[1].lower()
                                cat = categorize_extension(ext)

                                file_obj = ScannedFile(
                                    path=Path(entry.path),
                                    name=name,
                                    size=size,
                                    mtime=mtime,
                                    extension=ext or "[no ext]",
                                    category=cat,
                                )

                                # Update totals
                                result.total_files += 1
                                result.total_bytes += size
                                result.category_counts[cat] += 1
                                result.category_bytes[cat] += size
                                result.extension_counts[ext or "[no ext]"] += 1
                                result.extension_bytes[ext or "[no ext]"] += size

                                # Top-N bounded min-heap
                                file_counter += 1
                                if len(heap) < self.top_n:
                                    heapq.heappush(heap, (size, file_counter, file_obj))
                                elif size > heap[0][0]:
                                    heapq.heapreplace(heap, (size, file_counter, file_obj))

                            elif entry.is_dir(follow_symlinks=self.follow_symlinks):
                                result.total_dirs += 1
                                subdirectories.append(entry.path)

                        except (PermissionError, OSError) as entry_err:
                            result.errors_count += 1
                            result.errors.append((entry.path, str(entry_err)))

                        # Throttled progress callback (every 100 items or 100ms)
                        now = time.perf_counter()
                        if self.progress_callback and (now - last_progress_report >= 0.08):
                            self.progress_callback(result.total_files, result.total_bytes, entry.path)
                            last_progress_report = now

                    # Recurse into collected subdirectories
                    for subdir in subdirectories:
                        if self.cancel_event.is_set():
                            return
                        _traverse(subdir, current_depth + 1)

            except (PermissionError, OSError) as dir_err:
                result.errors_count += 1
                result.errors.append((current_dir, str(dir_err)))

        # Run traversal starting from root
        _traverse(str(root), current_depth=0)

        # Finalize Top-N list sorted descending by size
        sorted_top = sorted(heap, key=lambda item: item[0], reverse=True)
        result.largest_files = [item[2] for item in sorted_top]

        result.elapsed_seconds = round(time.perf_counter() - start_time, 3)
        result.cancelled = self.cancel_event.is_set()
        result.completed = not result.cancelled

        # Final progress notification
        if self.progress_callback:
            self.progress_callback(result.total_files, result.total_bytes, "Complete")

        return result
