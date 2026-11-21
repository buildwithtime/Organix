"""
Unit tests for QuarantineManager: isolating files, manifest tracking, restoration, and trashing.
"""

import unittest
from pathlib import Path
from tests.conftest import TempWorkspace
from organix.core.history_db import HistoryDatabase
from organix.core.quarantine import QuarantineManager


class TestQuarantineManager(unittest.TestCase):
    def test_quarantine_and_restore(self):
        with TempWorkspace() as ws:
            db = HistoryDatabase(db_path=ws.temp_dir / "history.db")
            vault_dir = ws.temp_dir / "vault"
            mgr = QuarantineManager(quarantine_dir=vault_dir, db=db)

            # Create sensitive/suspicious file
            sample = ws.create_file("downloads/malicious.bat", "@echo off\nexit")
            self.assertTrue(sample.exists())

            # 1. Quarantine file
            rec = mgr.quarantine_file(sample, reason="Suspicious batch script")
            self.assertFalse(sample.exists())
            self.assertTrue(rec.quarantine_path.exists())
            self.assertGreater(len(rec.sha256 or ""), 0)

            # 2. Verify active listing
            active = mgr.list_active()
            self.assertEqual(len(active), 1)
            self.assertEqual(active[0].quarantine_id, rec.quarantine_id)
            self.assertEqual(active[0].original_path, sample)

            # 3. Restore file
            restored_path = mgr.restore_file(rec.quarantine_id)
            self.assertEqual(restored_path, sample)
            self.assertTrue(sample.exists())
            self.assertFalse(rec.quarantine_path.exists())

            # 4. Verify no longer active
            self.assertEqual(len(mgr.list_active()), 0)


if __name__ == "__main__":
    unittest.main()
