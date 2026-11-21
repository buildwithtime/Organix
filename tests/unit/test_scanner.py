"""
Unit tests for StorageScanner: os.scandir traversal, heapq Top-N, depth limits, and cancellation.
"""

import threading
import unittest
from pathlib import Path
from tests.conftest import TempWorkspace
from organix.core.scanner import StorageScanner


class TestStorageScanner(unittest.TestCase):
    def test_scanner_aggregations(self):
        with TempWorkspace() as ws:
            # Create files with specific sizes and extensions
            ws.create_file("img1.png", "a" * 100)
            ws.create_file("img2.png", "a" * 200)
            ws.create_file("doc1.pdf", "b" * 300)
            ws.create_file("sub/doc2.pdf", "b" * 400)
            ws.create_file("sub/deep/code.py", "c" * 50)

            scanner = StorageScanner(top_n=10)
            result = scanner.scan(ws.temp_dir)

            self.assertTrue(result.completed)
            self.assertFalse(result.cancelled)
            self.assertEqual(result.total_files, 5)
            self.assertEqual(result.total_bytes, 100 + 200 + 300 + 400 + 50)
            self.assertEqual(result.category_counts["Images"], 2)
            self.assertEqual(result.category_counts["Documents"], 2)
            self.assertEqual(result.category_counts["Code & Data"], 1)
            self.assertEqual(result.category_bytes["Images"], 300)
            self.assertEqual(result.category_bytes["Documents"], 700)

    def test_heapq_top_n_bounded(self):
        with TempWorkspace() as ws:
            # Create 10 files with sizes 10, 20, 30 ... 100 bytes
            for i in range(1, 11):
                ws.create_file(f"file_{i:02d}.dat", "x" * (i * 10))

            # Request Top 3 largest files
            scanner = StorageScanner(top_n=3)
            result = scanner.scan(ws.temp_dir)

            self.assertEqual(len(result.largest_files), 3)
            # Largest should be file_10.dat (100 bytes), file_09.dat (90 bytes), file_08.dat (80 bytes)
            self.assertEqual(result.largest_files[0].size, 100)
            self.assertEqual(result.largest_files[0].name, "file_10.dat")
            self.assertEqual(result.largest_files[1].size, 90)
            self.assertEqual(result.largest_files[2].size, 80)

    def test_scanner_depth_limit(self):
        with TempWorkspace() as ws:
            ws.create_file("root.txt", "root")
            ws.create_file("level1/file1.txt", "lvl1")
            ws.create_file("level1/level2/file2.txt", "lvl2")

            # max_depth=0: only root directory files
            scanner_d0 = StorageScanner(max_depth=0)
            res_d0 = scanner_d0.scan(ws.temp_dir)
            self.assertEqual(res_d0.total_files, 1)
            self.assertEqual(res_d0.largest_files[0].name, "root.txt")

            # max_depth=1: root + level1
            scanner_d1 = StorageScanner(max_depth=1)
            res_d1 = scanner_d1.scan(ws.temp_dir)
            self.assertEqual(res_d1.total_files, 2)

    def test_scanner_cancellation(self):
        with TempWorkspace() as ws:
            for i in range(20):
                ws.create_file(f"folder_{i}/file.txt", "data")

            cancel_event = threading.Event()
            # Cancel immediately
            cancel_event.set()

            scanner = StorageScanner(cancel_event=cancel_event)
            result = scanner.scan(ws.temp_dir)

            self.assertTrue(result.cancelled)
            self.assertFalse(result.completed)

    def test_nonexistent_directory(self):
        scanner = StorageScanner()
        result = scanner.scan(Path("/nonexistent/directory/path/here"))
        self.assertFalse(result.completed)
        self.assertGreater(len(result.errors), 0)


if __name__ == "__main__":
    unittest.main()
