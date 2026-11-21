"""
Unit tests for cross-volume move fallback, Recycle Bin trash verification, and quarantine hash integrity.
"""

import errno
import os
import shutil
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.conftest import TempWorkspace
from organix.core.file_ops import safe_move_file, trash_file
from organix.core.history import FileAction, OperationStatus, OperationType, TransactionBatch
from organix.core.history_db import HistoryDatabase
from organix.core.quarantine import QuarantineManager
from organix.core.undo import UndoManager


class TestCrossVolumeAndSafetyBehavior(unittest.TestCase):
    def test_cross_volume_simulated_move_and_rollback(self):
        """
        Simulate cross-device link error (EXDEV) on os.rename to verify that
        shutil.move seamlessly falls back to copy+unlink across volumes,
        and that our UndoManager correctly rolls back the operation.
        """
        with TempWorkspace() as ws:
            db = HistoryDatabase(db_path=ws.temp_dir / "history.db")
            undo_mgr = UndoManager(db=db)

            src = ws.create_file("vol1/dataset.csv", "col1,col2\nval1,val2")
            dest = ws.temp_dir / "vol2/dataset.csv"

            real_rename = os.rename

            def mock_rename(src_path, dst_path, *args, **kwargs):
                # Raise EXDEV (Invalid cross-device link) to force shutil.move copy+unlink fallback
                raise OSError(errno.EXDEV, "Simulated cross-device link")

            with patch("os.rename", side_effect=mock_rename):
                res = safe_move_file(src, dest)
                self.assertTrue(res.success, f"Move failed: {res.error}")
                self.assertTrue(dest.exists())
                self.assertFalse(src.exists())

            # Record batch and test rollback across the simulated cross-volume boundary
            batch = TransactionBatch(batch_id="b-xvol-01", module_name="test")
            batch.add_action(FileAction(source=src, destination=dest, action_type=OperationType.MOVE, status=OperationStatus.SUCCESS))
            db.record_batch(batch, initial_status="SUCCESS")

            with patch("os.rename", side_effect=mock_rename):
                rb_res = undo_mgr.rollback_batch("b-xvol-01")
                self.assertTrue(rb_res.is_fully_restored)
                self.assertTrue(src.exists())
                self.assertFalse(dest.exists())
                self.assertEqual(src.read_text(encoding="utf-8"), "col1,col2\nval1,val2")

    def test_recycle_bin_behavior(self):
        """
        Verify trash_file removes the file from its working path safely
        via the Windows Recycle Bin without throwing unhandled exceptions.
        """
        with TempWorkspace() as ws:
            test_file = ws.create_file("trash_test/sample_to_delete.txt", "recoverable content")
            self.assertTrue(test_file.exists())

            trash_res = trash_file(test_file)
            self.assertTrue(trash_res.success, f"Trash failed: {trash_res.error}")
            self.assertFalse(test_file.exists(), "File should no longer be present at original path")

    def test_quarantine_hash_and_restore_integrity(self):
        """
        Verify quarantine vault correctly records exact SHA-256 hash and
        preserves exact binary byte content upon restoration.
        """
        with TempWorkspace() as ws:
            db = HistoryDatabase(db_path=ws.temp_dir / "history.db")
            vault = ws.temp_dir / "vault"
            mgr = QuarantineManager(quarantine_dir=vault, db=db)

            content = b"CRITICAL_BINARY_DATA_\x00\x01\x02\xff\xfe"
            target = ws.temp_dir / "payload.bin"
            target.write_bytes(content)

            rec = mgr.quarantine_file(target, reason="Automated integrity test")
            self.assertFalse(target.exists())

            import hashlib
            expected_hash = hashlib.sha256(content).hexdigest()
            self.assertEqual(rec.sha256, expected_hash)

            restored = mgr.restore_file(rec.quarantine_id)
            self.assertEqual(restored, target)
            self.assertTrue(target.exists())
            self.assertEqual(target.read_bytes(), content)


if __name__ == "__main__":
    unittest.main()
