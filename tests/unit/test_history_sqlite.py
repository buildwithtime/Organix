"""
Unit tests for SQLite-backed HistoryDatabase.
"""

import unittest
from pathlib import Path
from tests.conftest import TempWorkspace
from organix.core.history import FileAction, OperationStatus, OperationType, TransactionBatch
from organix.core.history_db import HistoryDatabase


class TestHistoryDatabase(unittest.TestCase):
    def test_database_initialization_and_batch_recording(self):
        with TempWorkspace() as ws:
            db_path = ws.temp_dir / "test_history.db"
            db = HistoryDatabase(db_path=db_path)

            batch = TransactionBatch(
                batch_id="b-test-01",
                module_name="organizer",
                description="Organized 2 files"
            )
            batch.add_action(
                FileAction(
                    source=Path("/tmp/src1.jpg"),
                    destination=Path("/tmp/dest1.jpg"),
                    action_type=OperationType.MOVE,
                    status=OperationStatus.SUCCESS,
                    file_size=1024,
                )
            )
            batch.add_action(
                FileAction(
                    source=Path("/tmp/src2.jpg"),
                    destination=Path("/tmp/dest2.jpg"),
                    action_type=OperationType.MOVE,
                    status=OperationStatus.SUCCESS,
                    file_size=2048,
                )
            )

            db.record_batch(batch, initial_status="SUCCESS")

            recent = db.get_recent_batches()
            self.assertEqual(len(recent), 1)
            self.assertEqual(recent[0]["batch_id"], "b-test-01")
            self.assertEqual(recent[0]["module_name"], "organizer")
            self.assertEqual(recent[0]["action_count"], 2)
            self.assertEqual(recent[0]["status"], "SUCCESS")

            actions = db.get_actions_for_batch("b-test-01")
            self.assertEqual(len(actions), 2)
            self.assertEqual(actions[0].action_type, OperationType.MOVE)
            self.assertEqual(actions[0].file_size, 1024)

    def test_update_batch_status(self):
        with TempWorkspace() as ws:
            db = HistoryDatabase(db_path=ws.temp_dir / "history.db")
            batch = TransactionBatch(batch_id="b-02", module_name="renamer")
            db.record_batch(batch, initial_status="SUCCESS")

            db.update_batch_status("b-02", "ROLLED_BACK", reverted_at="2026-11-21T12:00:00Z")
            recent = db.get_recent_batches()
            self.assertEqual(recent[0]["status"], "ROLLED_BACK")
            self.assertIsNotNone(recent[0]["reverted_at"])


if __name__ == "__main__":
    unittest.main()
