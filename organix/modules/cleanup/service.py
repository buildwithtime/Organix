"""
Intelligent Cleanup Service.
Coordinates duplicate analysis, stale cleanup, and recoverable removal.
"""

from __future__ import annotations

import os
import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from organix.core.file_ops import trash_file
from organix.core.history import FileAction, OperationStatus, OperationType, TransactionBatch
from organix.core.history_db import HistoryDatabase
from organix.core.quarantine import QuarantineManager
from organix.modules.cleanup.duplicates import (
    DuplicateFinder,
    DuplicateGroup,
    DuplicateScanResult,
    SelectionStrategy,
)
from organix.modules.cleanup.stale import CleanupCategory, CleanupItem, StaleFileAnalyzer
from organix.modules.documents.similarity import DocumentSimilarityFinder, SimilarDocumentPair


@dataclass
class CleanupExecutionResult:
    batch_id: str
    total_requested: int
    trashed_count: int
    quarantined_count: int
    deleted_dirs_count: int
    failed_count: int
    errors: list[str] = field(default_factory=list)


class CleanupService:
    """
    High-level business service for Cleanup and Duplicate operations.
    """

    def __init__(self, db: Optional[HistoryDatabase] = None, quarantine_mgr: Optional[QuarantineManager] = None):
        self.db = db or HistoryDatabase()
        self.quarantine_mgr = quarantine_mgr or QuarantineManager(db=self.db)

    def find_duplicates(
        self,
        root_dir: Path | str,
        min_size: int = 1,
        progress_callback: Optional[Callable[[str], None]] = None,
        cancel_event: Optional[threading.Event] = None,
    ) -> DuplicateScanResult:
        return DuplicateFinder.scan_for_duplicates(
            root_dir,
            min_size_bytes=min_size,
            progress_callback=progress_callback,
            cancel_event=cancel_event,
        )

    def find_similar_documents(
        self,
        root_dir: Path | str,
        extensions: Optional[list[str]] = None,
        min_similarity: float = 0.60,
        progress_callback: Optional[Callable[[str], None]] = None,
        cancel_event: Optional[threading.Event] = None,
    ) -> list[SimilarDocumentPair]:
        return DocumentSimilarityFinder.find_similar_documents(
            root_dir=root_dir,
            extensions=extensions,
            min_similarity=min_similarity,
            progress_callback=progress_callback,
            cancel_event=cancel_event,
        )

    def clean_duplicates(self, files_to_recycle: list[Path]) -> CleanupExecutionResult:
        """Convenience alias for trashing duplicate files."""
        return self.execute_cleanup(files_to_recycle=files_to_recycle)

    def find_stale_items(
        self,
        root_dir: Path | str,
        find_temp: bool = True,
        find_empty_files: bool = True,
        find_empty_dirs: bool = True,
        find_old: bool = False,
        old_days_threshold: int = 90,
    ) -> list[CleanupItem]:
        return StaleFileAnalyzer.scan(
            root_dir=root_dir,
            find_temp=find_temp,
            find_empty_files=find_empty_files,
            find_empty_dirs=find_empty_dirs,
            find_old=find_old,
            old_days_threshold=old_days_threshold,
        )

    def execute_cleanup(
        self,
        files_to_recycle: list[Path] = (),
        files_to_quarantine: list[Path] = (),
        empty_dirs_to_remove: list[Path] = (),
    ) -> CleanupExecutionResult:
        """
        Execute user-approved cleanup operations using Recycle Bin or Quarantine.
        """
        batch_id = f"batch-clean-{uuid.uuid4().hex[:8]}"
        trans_batch = TransactionBatch(
            batch_id=batch_id,
            module_name="cleanup_assistant",
            description=f"Cleaned {len(files_to_recycle)} to trash, {len(files_to_quarantine)} quarantined, {len(empty_dirs_to_remove)} empty dirs",
        )

        result = CleanupExecutionResult(
            batch_id=batch_id,
            total_requested=len(files_to_recycle) + len(files_to_quarantine) + len(empty_dirs_to_remove),
            trashed_count=0,
            quarantined_count=0,
            deleted_dirs_count=0,
            failed_count=0,
        )

        # 1. Recycle Bin
        for f in files_to_recycle:
            t_res = trash_file(f)
            if t_res.success:
                result.trashed_count += 1
                if t_res.action:
                    trans_batch.add_action(t_res.action)
            else:
                result.failed_count += 1
                result.errors.append(f"{f.name}: {t_res.error}")

        # 2. Quarantine
        for f in files_to_quarantine:
            try:
                rec = self.quarantine_mgr.quarantine_file(f, reason="User cleanup assistant quarantine")
                result.quarantined_count += 1
                trans_batch.add_action(FileAction(
                    source=f,
                    destination=rec.quarantine_path,
                    action_type=OperationType.MOVE,
                    status=OperationStatus.SUCCESS,
                    file_size=rec.file_size,
                ))
            except Exception as exc:
                result.failed_count += 1
                result.errors.append(f"{f.name}: {exc}")

        # 3. Empty directories
        for d in empty_dirs_to_remove:
            try:
                os.rmdir(str(d))
                result.deleted_dirs_count += 1
            except OSError as exc:
                result.failed_count += 1
                result.errors.append(f"{d.name}: {exc}")

        self.db.record_batch(trans_batch, initial_status="SUCCESS" if result.failed_count == 0 else "PARTIAL")
        return result
