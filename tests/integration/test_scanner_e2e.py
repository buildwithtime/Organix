"""
Integration tests: End-to-end scanner and dashboard service analysis on mock file systems.
"""

import unittest
from tests.conftest import TempWorkspace
from organix.modules.dashboard.service import DashboardService


class TestDashboardIntegration(unittest.TestCase):
    def test_dashboard_report_synthesis(self):
        with TempWorkspace() as ws:
            # Build representative workspace
            ws.create_file("media/vacation.mp4", "x" * 5000)
            ws.create_file("media/photo1.jpg", "x" * 2000)
            ws.create_file("media/photo2.png", "x" * 1500)
            ws.create_file("docs/report.pdf", "x" * 1000)
            ws.create_file("docs/notes.txt", "x" * 500)
            ws.create_file("code/script.py", "x" * 300)
            ws.create_file("archive.zip", "x" * 4000)

            service = DashboardService()
            report = service.analyze_sync(ws.temp_dir, top_n=5)

            self.assertTrue(report.scan_result.completed)
            self.assertEqual(report.total_files, 7)
            total_expected_bytes = 5000 + 2000 + 1500 + 1000 + 500 + 300 + 4000
            self.assertEqual(report.scan_result.total_bytes, total_expected_bytes)

            # Category percentages should be calculated and sorted descending by size
            self.assertGreater(len(report.categories), 0)
            # Largest category should be Videos (5000) or Archives (4000)
            self.assertEqual(report.categories[0].name, "Videos")
            self.assertEqual(report.categories[0].total_bytes, 5000)

            # Largest file should be vacation.mp4
            self.assertEqual(len(report.scan_result.largest_files), 5)
            self.assertEqual(report.scan_result.largest_files[0].name, "vacation.mp4")
            self.assertEqual(report.scan_result.largest_files[0].size, 5000)

            # Top extensions should be populated
            ext_names = [e.extension for e in report.top_extensions]
            self.assertIn(".mp4", ext_names)
            self.assertIn(".zip", ext_names)


if __name__ == "__main__":
    unittest.main()
