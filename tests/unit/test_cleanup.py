"""
Unit tests for DuplicateFinder, StaleFileAnalyzer, and CleanupService.
"""

import time
import unittest
from pathlib import Path
from tests.conftest import TempWorkspace
from organix.core.history_db import HistoryDatabase
from organix.modules.cleanup.duplicates import DuplicateFinder, SelectionStrategy
from organix.modules.cleanup.service import CleanupService
from organix.modules.cleanup.stale import CleanupCategory, StaleFileAnalyzer


class TestCleanupAssistant(unittest.TestCase):
    def test_duplicate_3_stage_detection(self):
        with TempWorkspace() as ws:
            # Create duplicates
            content_a = "EXACT_DUPLICATE_CONTENT_12345"
            content_b = "DIFFERENT_CONTENT_OF_SAME_LEN"
            content_c = "TOTALLY_UNIQUE_SHORT_CONTENT"

            ws.create_file("sub1/doc1.txt", content_a)
            ws.create_file("sub2/doc1_copy.txt", content_a)  # exact duplicate
            ws.create_file("sub3/doc2.txt", content_b)       # same length as doc1, but different content!
            ws.create_file("doc3.txt", content_c)

            groups = DuplicateFinder.scan_for_duplicates(ws.temp_dir, min_size_bytes=1)

            self.assertEqual(len(groups), 1, "Only doc1.txt and doc1_copy.txt should be detected as duplicates")
            group = groups[0]
            self.assertEqual(len(group.files), 2)
            self.assertEqual(group.file_size, len(content_a))
            self.assertEqual(group.duplicate_count, 1)

            # Test selection strategy (keep newest)
            removable = DuplicateFinder.select_removable_files(group, SelectionStrategy.KEEP_NEWEST)
            self.assertEqual(len(removable), 1)

    def test_stale_temp_and_empty_folder_detection(self):
        with TempWorkspace() as ws:
            # 1. Temp file
            ws.create_file("temp_cache.tmp", "junk")
            # 2. 0-byte file
            ws.create_file("empty.txt", "")
            # 3. Empty folder
            empty_dir = ws.temp_dir / "empty_folder"
            empty_dir.mkdir()
            # 4. Normal file
            ws.create_file("regular.docx", "valid document")

            items = StaleFileAnalyzer.scan(ws.temp_dir, find_temp=True, find_empty_files=True, find_empty_dirs=True)

            categories = [it.category for it in items]
            self.assertIn(CleanupCategory.TEMP_FILE, categories)
            self.assertIn(CleanupCategory.EMPTY_FILE, categories)
            self.assertIn(CleanupCategory.EMPTY_DIR, categories)
            self.assertEqual(len(items), 3)

    def test_cleanup_service_execution(self):
        with TempWorkspace() as ws:
            db = HistoryDatabase(db_path=ws.temp_dir / "history.db")
            service = CleanupService(db=db)

            empty_dir = ws.temp_dir / "dir_to_remove"
            empty_dir.mkdir()

            f_quarantine = ws.create_file("suspect.dmp", "memory dump")

            res = service.execute_cleanup(
                files_to_quarantine=[f_quarantine],
                empty_dirs_to_remove=[empty_dir],
            )

            self.assertEqual(res.quarantined_count, 1)
            self.assertEqual(res.deleted_dirs_count, 1)
            self.assertFalse(f_quarantine.exists())
            self.assertFalse(empty_dir.exists())

            # History batch recorded
            batches = db.get_recent_batches()
            self.assertEqual(len(batches), 1)
            self.assertEqual(batches[0]["module_name"], "cleanup_assistant")


if __name__ == "__main__":
    unittest.main()
