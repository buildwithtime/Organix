"""
Unit tests for UndoManager: reversing moves, renames, and safe collision handling on rollback.
"""

import shutil
import unittest
from pathlib import Path
from tests.conftest import TempWorkspace
from organix.core.history import FileAction, OperationStatus, OperationType, TransactionBatch
from organix.core.history_db import HistoryDatabase
from organix.core.undo import UndoManager


class TestUndoManager(unittest.TestCase):
    def test_rollback_move_batch(self):
        with TempWorkspace() as ws:
            db = HistoryDatabase(db_path=ws.temp_dir / "history.db")
            undo_mgr = UndoManager(db=db)

            # Create original files
            src1 = ws.create_file("source/file1.txt", "content1")
            src2 = ws.create_file("source/file2.txt", "content2")

            dest_dir = ws.temp_dir / "destination"
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest1 = dest_dir / "file1.txt"
            dest2 = dest_dir / "file2.txt"

            # Execute moves
            shutil.move(str(src1), str(dest1))
            shutil.move(str(src2), str(dest2))

            # Record batch in DB
            batch = TransactionBatch(batch_id="b-move-01", module_name="test")
            batch.add_action(FileAction(source=src1, destination=dest1, action_type=OperationType.MOVE, status=OperationStatus.SUCCESS))
            batch.add_action(FileAction(source=src2, destination=dest2, action_type=OperationType.MOVE, status=OperationStatus.SUCCESS))
            db.record_batch(batch, initial_status="SUCCESS")

            # Execute rollback
            res = undo_mgr.rollback_batch("b-move-01")
            self.assertTrue(res.is_fully_restored)
            self.assertEqual(res.restored_count, 2)
            self.assertEqual(res.failed_count, 0)

            # Verify files are back at original locations
            self.assertTrue(src1.exists())
            self.assertTrue(src2.exists())
            self.assertFalse(dest1.exists())
            self.assertFalse(dest2.exists())

            # Verify status in database
            recent = db.get_recent_batches()
            self.assertEqual(recent[0]["status"], "ROLLED_BACK")

    def test_rollback_collision_handling(self):
        with TempWorkspace() as ws:
            db = HistoryDatabase(db_path=ws.temp_dir / "history.db")
            undo_mgr = UndoManager(db=db)

            src = ws.create_file("work/report.pdf", "original content")
            dest = ws.temp_dir / "archive/report.pdf"
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dest))

            # Record move
            batch = TransactionBatch(batch_id="b-collision-01", module_name="test")
            batch.add_action(FileAction(source=src, destination=dest, action_type=OperationType.MOVE, status=OperationStatus.SUCCESS))
            db.record_batch(batch, initial_status="SUCCESS")

            # Simulate: user placed a new file at 'work/report.pdf' before undo
            ws.create_file("work/report.pdf", "new conflicting file")

            # Rollback should NOT overwrite the new file; it must apply unique_destination!
            res = undo_mgr.rollback_batch("b-collision-01")
            self.assertTrue(res.is_fully_restored)

            # Both files must exist without data loss!
            self.assertTrue(src.exists())
            self.assertEqual(src.read_text(encoding="utf-8"), "new conflicting file")

            restored_candidate = ws.temp_dir / "work/report (1).pdf"
            self.assertTrue(restored_candidate.exists())
            self.assertEqual(restored_candidate.read_text(encoding="utf-8"), "original content")


if __name__ == "__main__":
    unittest.main()
