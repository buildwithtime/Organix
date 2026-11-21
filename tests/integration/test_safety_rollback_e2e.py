"""
Integration tests: Safety rollback on batch operation failures.
"""

import unittest
from pathlib import Path
from tests.conftest import TempWorkspace
from organix.core.file_ops import safe_move_batch


class TestSafetyRollbackIntegration(unittest.TestCase):
    def test_batch_move_automatic_rollback_on_failure(self):
        with TempWorkspace() as ws:
            # Create 3 source files
            f1 = ws.create_file("file1.txt", "c1")
            f2 = ws.create_file("file2.txt", "c2")
            f3 = ws.create_file("file3.txt", "c3")

            target_dir = ws.temp_dir / "dest"
            target_dir.mkdir(parents=True, exist_ok=True)

            # Planned items: 1 and 2 are valid, 3 points to a non-existent source
            items = [
                (f1, target_dir / "file1.txt"),
                (f2, target_dir / "file2.txt"),
                (ws.temp_dir / "ghost_file.txt", target_dir / "ghost.txt"),  # will fail!
            ]

            # Execute with auto_rollback_on_failure=True
            res = safe_move_batch(items, auto_rollback_on_failure=True)

            self.assertTrue(res.auto_rolled_back)
            self.assertEqual(res.failed_count, 1)
            self.assertEqual(res.moved_count, 0)

            # Crucial verification: f1 and f2 were restored to their original paths!
            self.assertTrue(f1.exists())
            self.assertTrue(f2.exists())
            self.assertFalse((target_dir / "file1.txt").exists())
            self.assertFalse((target_dir / "file2.txt").exists())


if __name__ == "__main__":
    unittest.main()
