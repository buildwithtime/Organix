"""
Dashboard Service: Coordinates non-blocking storage analysis and statistical aggregations.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from organix.core.scanner import ScanResult, StorageScanner
from organix.core.taxonomy import CATEGORY_COLORS, format_size


@dataclass
class CategorySummary:
    """Summary metrics for a specific file category."""
    name: str
    file_count: int
    total_bytes: int
    formatted_size: str
    percentage_bytes: float
    percentage_count: float
    color: str


@dataclass
class ExtensionSummary:
    """Summary metrics for a specific file extension."""
    extension: str
    category: str
    file_count: int
    total_bytes: int
    formatted_size: str
    percentage_bytes: float


@dataclass
class DashboardReport:
    """Synthesized dashboard dataset ready for UI rendering."""
    scan_result: ScanResult
    categories: list[CategorySummary]
    top_extensions: list[ExtensionSummary]
    largest_files_count: int

    @property
    def total_size_str(self) -> str:
        return self.scan_result.formatted_total_size

    @property
    def total_files(self) -> int:
        return self.scan_result.total_files

    @property
    def total_dirs(self) -> int:
        return self.scan_result.total_dirs

    @property
    def duration_str(self) -> str:
        return f"{self.scan_result.elapsed_seconds:.2f}s"

    @property
    def speed_str(self) -> str:
        return f"{self.scan_result.scan_speed_files_per_sec:,.0f} files/sec"


class DashboardService:
    """
    Manages background scan execution and transforms raw scan results
    into rich analytical data for the UI.
    """

    def __init__(self):
        self._current_scanner: Optional[StorageScanner] = None
        self._cancel_event = threading.Event()
        self._worker_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

    def is_scanning(self) -> bool:
        with self._lock:
            return self._worker_thread is not None and self._worker_thread.is_alive()

    def cancel(self) -> None:
        """Signal the running scan to stop cooperatively."""
        self._cancel_event.set()

    def analyze(
        self,
        directory: str | Path,
        max_depth: Optional[int] = None,
        follow_symlinks: bool = False,
        top_n: int = 50,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        on_complete: Optional[Callable[[DashboardReport], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
    ) -> None:
        """
        Launch analysis in a background daemon thread.
        """
        with self._lock:
            if self.is_scanning():
                if on_error:
                    on_error("A scan is already in progress.")
                return

            self._cancel_event.clear()
            self._current_scanner = StorageScanner(
                top_n=top_n,
                follow_symlinks=follow_symlinks,
                max_depth=max_depth,
                progress_callback=progress_callback,
                cancel_event=self._cancel_event,
            )

        def _worker():
            try:
                assert self._current_scanner is not None
                scan_res = self._current_scanner.scan(directory)
                report = self.generate_report(scan_res)
                if on_complete:
                    on_complete(report)
            except Exception as exc:
                if on_error:
                    on_error(str(exc))

        self._worker_thread = threading.Thread(target=_worker, daemon=True)
        self._worker_thread.start()

    def analyze_sync(
        self,
        directory: str | Path,
        max_depth: Optional[int] = None,
        follow_symlinks: bool = False,
        top_n: int = 50,
    ) -> DashboardReport:
        """Synchronous analysis helper for testing or CLI operations."""
        scanner = StorageScanner(
            top_n=top_n,
            follow_symlinks=follow_symlinks,
            max_depth=max_depth,
            cancel_event=threading.Event(),
        )
        scan_res = scanner.scan(directory)
        return self.generate_report(scan_res)

    @staticmethod
    def generate_report(result: ScanResult) -> DashboardReport:
        """Transform raw ScanResult into structured dashboard summaries."""
        total_bytes = max(1, result.total_bytes)
        total_files = max(1, result.total_files)

        # 1. Category summaries sorted by size descending
        categories: list[CategorySummary] = []
        for cat_name, count in result.category_counts.items():
            cat_bytes = result.category_bytes.get(cat_name, 0)
            categories.append(
                CategorySummary(
                    name=cat_name,
                    file_count=count,
                    total_bytes=cat_bytes,
                    formatted_size=format_size(cat_bytes),
                    percentage_bytes=round((cat_bytes / total_bytes) * 100.0, 1),
                    percentage_count=round((count / total_files) * 100.0, 1),
                    color=CATEGORY_COLORS.get(cat_name, "#9E9E9E"),
                )
            )
        categories.sort(key=lambda c: c.total_bytes, reverse=True)

        # 2. Top extension summaries (top 15)
        top_exts: list[ExtensionSummary] = []
        for ext, count in result.extension_counts.items():
            ext_bytes = result.extension_bytes.get(ext, 0)
            from organix.core.taxonomy import categorize_extension
            cat = categorize_extension(ext)
            top_exts.append(
                ExtensionSummary(
                    extension=ext,
                    category=cat,
                    file_count=count,
                    total_bytes=ext_bytes,
                    formatted_size=format_size(ext_bytes),
                    percentage_bytes=round((ext_bytes / total_bytes) * 100.0, 1),
                )
            )
        top_exts.sort(key=lambda e: e.total_bytes, reverse=True)
        top_exts = top_exts[:15]

        return DashboardReport(
            scan_result=result,
            categories=categories,
            top_extensions=top_exts,
            largest_files_count=len(result.largest_files),
        )
