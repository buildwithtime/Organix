"""
Undo Service: Reverts completed file operation batches safely and in reverse order.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from organix.core.history import FileAction, OperationStatus, OperationType
from organix.core.history_db import HistoryDatabase
from organix.core.safety import unique_destination


@dataclass
class RollbackItemResult:
    source: Path
    target: Path
    success: bool
    error: Optional[str] = None


@dataclass
class RollbackBatchResult:
    batch_id: str
    total_actions: int
    restored_count: int
    failed_count: int
    items: list[RollbackItemResult] = field(default_factory=list)

    @property
    def is_fully_restored(self) -> bool:
        return self.failed_count == 0 and self.total_actions > 0


class UndoManager:
    """
    Coordinates atomic or best-effort rollback of completed transaction batches.
    """

    def __init__(self, db: Optional[HistoryDatabase] = None):
        self.db = db or HistoryDatabase()

    def rollback_batch(self, batch_id: str) -> RollbackBatchResult:
        """
        Roll back a batch by reversing successful MOVE, RENAME, or QUARANTINE actions.
        Actions are reversed in descending order of step execution.
        """
        actions = self.db.get_actions_for_batch(batch_id)
        result = RollbackBatchResult(
            batch_id=batch_id,
            total_actions=len(actions),
            restored_count=0,
            failed_count=0,
        )

        if not actions:
            result.failed_count = 1
            return result

        # Reverse order: last operation reverted first
        reversed_actions = list(reversed(actions))

        for act in reversed_actions:
            # We can reverse MOVE, RENAME, or QUARANTINE actions that succeeded
            if act.status != OperationStatus.SUCCESS:
                continue

            current_location = act.destination
            original_location = act.source

            if not current_location.exists():
                err = f"File no longer exists at destination: {current_location}"
                result.failed_count += 1
                result.items.append(RollbackItemResult(current_location, original_location, False, err))
                continue

            try:
                # Ensure original parent directory exists
                original_location.parent.mkdir(parents=True, exist_ok=True)

                # Avoid overwriting if a file was placed at original location in the interim
                final_dest = original_location
                if original_location.exists():
                    final_dest = unique_destination(original_location)

                shutil.move(str(current_location), str(final_dest))
                result.restored_count += 1
                result.items.append(RollbackItemResult(current_location, final_dest, True))
            except (PermissionError, OSError) as exc:
                result.failed_count += 1
                result.items.append(RollbackItemResult(current_location, original_location, False, str(exc)))

        # Update batch status in database
        now = datetime.now(timezone.utc).isoformat()
        if result.is_fully_restored:
            self.db.update_batch_status(batch_id, "ROLLED_BACK", reverted_at=now)
        elif result.restored_count > 0:
            self.db.update_batch_status(batch_id, "PARTIALLY_ROLLED_BACK", reverted_at=now)

        return result
