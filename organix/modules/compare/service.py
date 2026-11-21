"""
Folder comparison service: Compares two directory trees, detecting missing, modified, and identical files.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable, Optional

from organix.core.file_ops import safe_move_file
from organix.core.history import FileAction, OperationStatus, OperationType, TransactionBatch
from organix.core.history_db import HistoryDatabase
from organix.core.safety import unique_destination
from organix.core.taxonomy import format_size


class ComparisonStatus(str, Enum):
    ONLY_IN_A = "ONLY_IN_A"
    ONLY_IN_B = "ONLY_IN_B"
    IDENTICAL = "IDENTICAL"
    MODIFIED = "MODIFIED"


@dataclass
class FileDiffItem:
    relative_path: Path
    status: ComparisonStatus
    size_a: Optional[int] = None
    size_b: Optional[int] = None
    mtime_a: Optional[float] = None
    mtime_b: Optional[float] = None
    hash_a: Optional[str] = None
    hash_b: Optional[str] = None

    @property
    def formatted_size_a(self) -> str:
        return format_size(self.size_a) if self.size_a is not None else "—"

    @property
    def formatted_size_b(self) -> str:
        return format_size(self.size_b) if self.size_b is not None else "—"


@dataclass
class FolderComparisonReport:
    folder_a: Path
    folder_b: Path
    items: list[FileDiffItem] = field(default_factory=list)
    total_in_a: int = 0
    total_in_b: int = 0
    identical_count: int = 0
    modified_count: int = 0
    only_in_a_count: int = 0
    only_in_b_count: int = 0
    elapsed_seconds: float = 0.0


def compute_file_hash(path: Path) -> str:
    """Compute streaming SHA-256 hash for file content."""
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            while chunk := f.read(65536):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return ""


class FolderComparer:
    """
    Compares two folder hierarchies with size, timestamp, and optional hash checks.
    """

    @staticmethod
    def _scan_folder_map(folder: Path) -> dict[Path, tuple[int, float]]:
        """Map relative Path -> (size, mtime) for all regular files."""
        result: dict[Path, tuple[int, float]] = {}
        for root, dirs, files in os.walk(str(folder)):
            # Skip hidden and system folders
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("__pycache__", "$RECYCLE.BIN")]
            rel_dir = Path(root).relative_to(folder)
            for fname in files:
                if fname.startswith("."):
                    continue
                file_rel = rel_dir / fname if str(rel_dir) != "." else Path(fname)
                full_path = folder / file_rel
                try:
                    stat_res = full_path.stat()
                    result[file_rel] = (stat_res.st_size, stat_res.st_mtime)
                except OSError:
                    pass
        return result

    @classmethod
    def compare(
        cls,
        folder_a: str | Path,
        folder_b: str | Path,
        use_hash: bool = False,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
    ) -> FolderComparisonReport:
        import time
        start_time = time.perf_counter()

        fa = Path(folder_a).resolve()
        fb = Path(folder_b).resolve()

        if not fa.is_dir():
            raise ValueError(f"Folder A is not a directory: {fa}")
        if not fb.is_dir():
            raise ValueError(f"Folder B is not a directory: {fb}")

        map_a = cls._scan_folder_map(fa)
        map_b = cls._scan_folder_map(fb)

        all_rel_paths = sorted(set(map_a.keys()) | set(map_b.keys()), key=lambda p: str(p).lower())
        total_items = len(all_rel_paths)

        report = FolderComparisonReport(
            folder_a=fa,
            folder_b=fb,
            total_in_a=len(map_a),
            total_in_b=len(map_b),
        )

        for idx, rel_path in enumerate(all_rel_paths, start=1):
            in_a = rel_path in map_a
            in_b = rel_path in map_b

            if in_a and not in_b:
                size_a, mtime_a = map_a[rel_path]
                report.items.append(FileDiffItem(
                    relative_path=rel_path,
                    status=ComparisonStatus.ONLY_IN_A,
                    size_a=size_a,
                    mtime_a=mtime_a,
                ))
                report.only_in_a_count += 1

            elif in_b and not in_a:
                size_b, mtime_b = map_b[rel_path]
                report.items.append(FileDiffItem(
                    relative_path=rel_path,
                    status=ComparisonStatus.ONLY_IN_B,
                    size_b=size_b,
                    mtime_b=mtime_b,
                ))
                report.only_in_b_count += 1

            else:
                size_a, mtime_a = map_a[rel_path]
                size_b, mtime_b = map_b[rel_path]

                is_identical = (size_a == size_b)

                hash_a = None
                hash_b = None
                if use_hash and is_identical:
                    hash_a = compute_file_hash(fa / rel_path)
                    hash_b = compute_file_hash(fb / rel_path)
                    is_identical = (hash_a == hash_b and hash_a != "")

                if is_identical:
                    report.items.append(FileDiffItem(
                        relative_path=rel_path,
                        status=ComparisonStatus.IDENTICAL,
                        size_a=size_a,
                        size_b=size_b,
                        mtime_a=mtime_a,
                        mtime_b=mtime_b,
                        hash_a=hash_a,
                        hash_b=hash_b,
                    ))
                    report.identical_count += 1
                else:
                    report.items.append(FileDiffItem(
                        relative_path=rel_path,
                        status=ComparisonStatus.MODIFIED,
                        size_a=size_a,
                        size_b=size_b,
                        mtime_a=mtime_a,
                        mtime_b=mtime_b,
                        hash_a=hash_a,
                        hash_b=hash_b,
                    ))
                    report.modified_count += 1

            if progress_callback and idx % 25 == 0:
                progress_callback(idx, total_items, str(rel_path))

        report.elapsed_seconds = round(time.perf_counter() - start_time, 3)
        return report

    @staticmethod
    def sync_missing_files(
        source_root: Path,
        dest_root: Path,
        items_to_copy: list[FileDiffItem],
        db: Optional[HistoryDatabase] = None,
    ) -> int:
        """
        Safely copy missing files from source_root to dest_root with collision protection
        and transaction logging into Operation History.
        """
        database = db or HistoryDatabase()
        batch_id = f"batch-sync-{uuid.uuid4().hex[:8]}"
        trans_batch = TransactionBatch(
            batch_id=batch_id,
            module_name="comparison_sync",
            description=f"Copied {len(items_to_copy)} files from {source_root.name} to {dest_root.name}",
        )

        copied = 0
        for item in items_to_copy:
            src = source_root / item.relative_path
            dst = dest_root / item.relative_path

            if not src.is_file():
                continue

            dst.parent.mkdir(parents=True, exist_ok=True)
            final_dst = dst
            if dst.exists():
                final_dst = unique_destination(dst)

            shutil.copy2(str(src), str(final_dst))
            copied += 1

            trans_batch.add_action(FileAction(
                source=src,
                destination=final_dst,
                action_type=OperationType.COPY,
                status=OperationStatus.SUCCESS,
                file_size=item.size_a or (src.stat().st_size if src.exists() else 0),
            ))

        database.record_batch(trans_batch, initial_status="SUCCESS")
        return copied
