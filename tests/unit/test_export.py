"""
Unit tests for CSV and Excel (.xlsx) report generation.
"""

import csv
import unittest
from pathlib import Path
from tests.conftest import TempWorkspace
from organix.core.export import export_to_csv, export_to_excel


class TestReportExporter(unittest.TestCase):
    def test_export_to_csv(self):
        with TempWorkspace() as ws:
            out_file = ws.temp_dir / "test_report.csv"
            headers = ["Name", "Category", "Size"]
            rows = [
                ["photo.jpg", "Images", "1.5 MB"],
                ["document.pdf", "Documents", "500 KB"],
            ]

            res_path = export_to_csv(out_file, headers, rows)
            self.assertTrue(res_path.is_file())

            with open(res_path, "r", encoding="utf-8") as f:
                reader = list(csv.reader(f))
                self.assertEqual(len(reader), 3)
                self.assertEqual(reader[0], headers)
                self.assertEqual(reader[1], rows[0])

    def test_export_to_excel(self):
        with TempWorkspace() as ws:
            out_file = ws.temp_dir / "test_report.xlsx"
            sheets = {
                "Summary": (["Metric", "Value"], [["Total Files", "1,200"], ["Storage", "5.4 GB"]]),
                "Details": (["ID", "Name"], [["1", "Alpha"], ["2", "Beta"]]),
            }

            res_path = export_to_excel(out_file, sheets)
            self.assertTrue(res_path.is_file())
            self.assertGreater(res_path.stat().st_size, 1000)

            # If openpyxl is installed, verify sheets and content
            try:
                import openpyxl
                wb = openpyxl.load_workbook(str(res_path))
                self.assertIn("Summary", wb.sheetnames)
                self.assertIn("Details", wb.sheetnames)
                ws_summary = wb["Summary"]
                self.assertEqual(ws_summary["A1"].value, "Metric")
                self.assertEqual(ws_summary["A2"].value, "Total Files")
            except ImportError:
                pass


if __name__ == "__main__":
    unittest.main()
