"""
Unit tests for transaction logging and undo history data structures.
"""

import unittest
from pathlib import Path
from organix.core.history import (
    FileAction,
    TransactionBatch,
    OperationType,
    OperationStatus,
)


class TestHistoryModels(unittest.TestCase):
    def test_transaction_batch_reversibility(self):
        batch = TransactionBatch(
            batch_id="batch-001",
            module_name="organizer",
            description="Moved 2 files to creator folders"
        )
        action1 = FileAction(
            source=Path("/tmp/source1.jpg"),
            destination=Path("/tmp/dest1.jpg"),
            action_type=OperationType.MOVE,
            status=OperationStatus.SUCCESS
        )
        action2 = FileAction(
            source=Path("/tmp/source2.jpg"),
            destination=Path("/tmp/dest2.jpg"),
            action_type=OperationType.MOVE,
            status=OperationStatus.SUCCESS
        )
        batch.add_action(action1)
        batch.add_action(action2)

        self.assertTrue(batch.is_reversible)

    def test_transaction_batch_failed_action_not_reversible(self):
        batch = TransactionBatch(
            batch_id="batch-002",
            module_name="organizer"
        )
        action1 = FileAction(
            source=Path("/tmp/source1.jpg"),
            destination=Path("/tmp/dest1.jpg"),
            action_type=OperationType.MOVE,
            status=OperationStatus.SUCCESS
        )
        action2 = FileAction(
            source=Path("/tmp/source2.jpg"),
            destination=Path("/tmp/dest2.jpg"),
            action_type=OperationType.MOVE,
            status=OperationStatus.FAILED
        )
        batch.add_action(action1)
        batch.add_action(action2)

        self.assertFalse(batch.is_reversible)


if __name__ == "__main__":
    unittest.main()
