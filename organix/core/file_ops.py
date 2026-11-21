"""
Managed file operations with safety checks and error handling.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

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
