"""
Transaction logging and undo records for file operations.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional


class OperationType(str, Enum):
    MOVE = "MOVE"
    RENAME = "RENAME"
    COPY = "COPY"
    TRASH = "TRASH"


class OperationStatus(str, Enum):
    PENDING = "PENDING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    ROLLED_BACK = "ROLLED_BACK"


@dataclass
class FileAction:
    """Represents a single file mutation step in an operation batch."""
    source: Path
    destination: Path
    action_type: OperationType
    status: OperationStatus = OperationStatus.PENDING
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    error_message: Optional[str] = None
    file_size: Optional[int] = None


@dataclass
class TransactionBatch:
    """Represents an atomic or grouped batch of file actions."""
    batch_id: str
    module_name: str
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    actions: list[FileAction] = field(default_factory=list)
    description: str = ""

    def add_action(self, action: FileAction) -> None:
        self.actions.append(action)

    @property
    def is_reversible(self) -> bool:
        """Determines if the batch can be safely rolled back."""
        return all(
            action.action_type in (OperationType.MOVE, OperationType.RENAME)
            and action.status == OperationStatus.SUCCESS
            for action in self.actions
        )
