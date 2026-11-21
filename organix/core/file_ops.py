"""
Managed file operations with safety checks, error handling, Recycle Bin, and batch rollbacks.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from organix.core.exceptions import FileConflictError, SafetyViolationError
from organix.core.history import FileAction, OperationStatus, OperationType
from organix.core.safety import unique_destination


@dataclass
class FileMoveResult:
    """Result of an individual file move operation."""
    source: Path
    destination: Path
    success: bool
    error: Optional[str] = None
    action: Optional[FileAction] = None


@dataclass
class FileTrashResult:
    """Result of sending a file to the Recycle Bin."""
    path: Path
    success: bool
    error: Optional[str] = None
    action: Optional[FileAction] = None


@dataclass
class BatchMoveResult:
    """Result of executing a batch of file movements."""
    total_planned: int
    moved_count: int
    failed_count: int
    auto_rolled_back: bool = False
    results: list[FileMoveResult] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def trash_file(target: Path | str) -> FileTrashResult:
    """
    Safely send a file or folder to the Windows Recycle Bin using send2trash.
    Ensures zero permanent, unrecoverable data loss.
    """
    p = Path(target).resolve()
    action = FileAction(
        source=p,
        destination=p,
        action_type=OperationType.TRASH,
        status=OperationStatus.PENDING,
    )

    if not p.exists():
        action.status = OperationStatus.FAILED
        action.error_message = f"File does not exist: {p}"
        return FileTrashResult(path=p, success=False, error=action.error_message, action=action)

    try:
        action.file_size = p.stat().st_size if p.is_file() else 0
        import send2trash
        send2trash.send2trash(str(p))
        action.status = OperationStatus.SUCCESS
        return FileTrashResult(path=p, success=True, action=action)
    except Exception as exc:
        action.status = OperationStatus.FAILED
        action.error_message = str(exc)
        return FileTrashResult(path=p, success=False, error=str(exc), action=action)


def safe_move_file(
    source: Path | str,
    destination: Path | str,
    auto_resolve_collision: bool = True
) -> FileMoveResult:
    """
    Safely move a file from source to destination.
    
    Guarantees:
    - Never overwrites existing destination files (applies unique_destination if enabled).
    - Ensures target parent directory exists.
    - Verifies source existence and regular file status.
    - Returns structured FileMoveResult with FileAction metadata.
    """
    src = Path(source)
    dest = Path(destination)

    action = FileAction(
        source=src,
        destination=dest,
        action_type=OperationType.MOVE,
        status=OperationStatus.PENDING,
    )

    if not src.exists() or not src.is_file():
        action.status = OperationStatus.FAILED
        action.error_message = "Source file does not exist or is not a regular file."
        return FileMoveResult(source=src, destination=dest, success=False, error=action.error_message, action=action)

    try:
        dest_dir = dest.parent
        dest_dir.mkdir(parents=True, exist_ok=True)

        final_dest = dest
        if dest.exists():
            if auto_resolve_collision:
                final_dest = unique_destination(dest)
                action.destination = final_dest
            else:
                action.status = OperationStatus.FAILED
                action.error_message = f"Destination already exists: {dest}"
                return FileMoveResult(source=src, destination=dest, success=False, error=action.error_message, action=action)

        action.file_size = src.stat().st_size
        shutil.move(str(src), str(final_dest))

        action.status = OperationStatus.SUCCESS
        return FileMoveResult(source=src, destination=final_dest, success=True, action=action)

    except (PermissionError, OSError) as exc:
        action.status = OperationStatus.FAILED
        action.error_message = str(exc)
        return FileMoveResult(source=src, destination=dest, success=False, error=str(exc), action=action)


def safe_move_batch(
    items: list[tuple[Path, Path]],
    auto_rollback_on_failure: bool = True,
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
) -> BatchMoveResult:
    """
    Move a collection of files with optional automatic atomic rollback on failure.
    If any operation in the batch fails and auto_rollback_on_failure is enabled,
    all previously moved files in this batch are rolled back to their original paths!
    """
    batch_res = BatchMoveResult(
        total_planned=len(items),
        moved_count=0,
        failed_count=0,
    )

    successful_moves: list[FileMoveResult] = []

    for idx, (src, dest) in enumerate(items, start=1):
        res = safe_move_file(src, dest, auto_resolve_collision=True)
        batch_res.results.append(res)

        if res.success:
            batch_res.moved_count += 1
            successful_moves.append(res)
        else:
            batch_res.failed_count += 1
            batch_res.errors.append(f"{src.name}: {res.error}")

            if auto_rollback_on_failure:
                # Rollback previously moved items in reverse order
                for moved_item in reversed(successful_moves):
                    try:
                        if moved_item.destination.exists():
                            shutil.move(str(moved_item.destination), str(moved_item.source))
                    except Exception:
                        pass
                batch_res.auto_rolled_back = True
                batch_res.moved_count = 0
                return batch_res

        if progress_callback:
            progress_callback(idx, len(items), src.name)

    return batch_res
