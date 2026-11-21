"""
Unit tests for file taxonomy categorization and size formatting.
"""

import unittest
from pathlib import Path
from organix.core.taxonomy import categorize_extension, categorize_file, format_size


class TestTaxonomy(unittest.TestCase):
    def test_categorize_extension(self):
        self.assertEqual(categorize_extension(".jpg"), "Images")
        self.assertEqual(categorize_extension("PNG"), "Images")
        self.assertEqual(categorize_extension(".mp4"), "Videos")
        self.assertEqual(categorize_extension(".mp3"), "Audio")
        self.assertEqual(categorize_extension(".pdf"), "Documents")
        self.assertEqual(categorize_extension(".zip"), "Archives")
        self.assertEqual(categorize_extension(".py"), "Code & Data")
        self.assertEqual(categorize_extension(".exe"), "Executables")
        self.assertEqual(categorize_extension(".tmp"), "System & Temp")
        self.assertEqual(categorize_extension(".xyz999"), "Other")
        self.assertEqual(categorize_extension(""), "Other")

    def test_categorize_file(self):
        self.assertEqual(categorize_file("photo.jpg"), "Images")
        self.assertEqual(categorize_file(Path("C:/docs/report.pdf")), "Documents")
        self.assertEqual(categorize_file("archive.tar.gz"), "Archives")
        self.assertEqual(categorize_file("no_extension_file"), "Other")

    def test_format_size(self):
        self.assertEqual(format_size(0), "0 B")
        self.assertEqual(format_size(512), "512 B")
        self.assertEqual(format_size(1024), "1.00 KB")
        self.assertEqual(format_size(1024 * 1024), "1.00 MB")
        self.assertEqual(format_size(1024 * 1024 * 1024 * 2), "2.00 GB")
        self.assertEqual(format_size(-5), "0 B")


if __name__ == "__main__":
    unittest.main()
