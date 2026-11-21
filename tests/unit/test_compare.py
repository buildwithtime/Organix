"""
Unit tests for Folder Comparison service and safe synchronization.
"""

import unittest
from pathlib import Path
from tests.conftest import TempWorkspace
from organix.core.history_db import HistoryDatabase
from organix.modules.compare.service import ComparisonStatus, FolderComparer


class TestFolderComparer(unittest.TestCase):
    def test_compare_identical_and_differences(self):
        with TempWorkspace() as ws:
            dir_a = ws.temp_dir / "folder_a"
            dir_b = ws.temp_dir / "folder_b"
            dir_a.mkdir()
            dir_b.mkdir()

            # 1. Identical file
            (dir_a / "same.txt").write_text("identical content", encoding="utf-8")
            (dir_b / "same.txt").write_text("identical content", encoding="utf-8")

            # 2. Only in A
            (dir_a / "extra_a.txt").write_text("only a", encoding="utf-8")

            # 3. Only in B
            (dir_b / "sub").mkdir()
            (dir_b / "sub" / "extra_b.txt").write_text("only b", encoding="utf-8")

            # 4. Modified file (same relative path, different content/size)
            (dir_a / "mod.txt").write_text("short", encoding="utf-8")
            (dir_b / "mod.txt").write_text("longer modified text", encoding="utf-8")

            report = FolderComparer.compare(dir_a, dir_b, use_hash=True)

            self.assertEqual(report.identical_count, 1)
            self.assertEqual(report.only_in_a_count, 1)
            self.assertEqual(report.only_in_b_count, 1)
            self.assertEqual(report.modified_count, 1)

            # Check individual statuses
            status_map = {str(item.relative_path).replace("\\", "/"): item.status for item in report.items}
            self.assertEqual(status_map["same.txt"], ComparisonStatus.IDENTICAL)
            self.assertEqual(status_map["extra_a.txt"], ComparisonStatus.ONLY_IN_A)
            self.assertEqual(status_map["sub/extra_b.txt"], ComparisonStatus.ONLY_IN_B)
            self.assertEqual(status_map["mod.txt"], ComparisonStatus.MODIFIED)

    def test_sync_missing_files_with_history(self):
        with TempWorkspace() as ws:
            db = HistoryDatabase(db_path=ws.temp_dir / "history.db")
            dir_a = ws.temp_dir / "folder_a"
            dir_b = ws.temp_dir / "folder_b"
            dir_a.mkdir()
            dir_b.mkdir()

            (dir_a / "file1.txt").write_text("file 1 content", encoding="utf-8")
            (dir_a / "file2.txt").write_text("file 2 content", encoding="utf-8")

            report = FolderComparer.compare(dir_a, dir_b)
            self.assertEqual(report.only_in_a_count, 2)

            missing_in_b = [item for item in report.items if item.status == ComparisonStatus.ONLY_IN_A]
            copied = FolderComparer.sync_missing_files(dir_a, dir_b, missing_in_b, db=db)
            self.assertEqual(copied, 2)

            # Verify files exist in B
            self.assertTrue((dir_b / "file1.txt").exists())
            self.assertTrue((dir_b / "file2.txt").exists())
            self.assertEqual((dir_b / "file1.txt").read_text(encoding="utf-8"), "file 1 content")

            # Verify history record
            batches = db.get_recent_batches()
            self.assertEqual(len(batches), 1)
            self.assertEqual(batches[0]["module_name"], "comparison_sync")


if __name__ == "__main__":
    unittest.main()
