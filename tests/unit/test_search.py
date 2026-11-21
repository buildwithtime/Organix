"""
Unit tests for SearchEngine: query parsing, regex matching, category, size, and date filtering.
"""

import time
import unittest
from pathlib import Path
from tests.conftest import TempWorkspace
from organix.modules.search.service import SearchEngine, SearchQuery


class TestSearchEngine(unittest.TestCase):
    def test_search_filename_and_regex(self):
        with TempWorkspace() as ws:
            ws.create_file("project_alpha_v1.txt")
            ws.create_file("project_beta_v2.txt")
            ws.create_file("notes.md")

            # Simple substring search
            q1 = SearchQuery(text="alpha")
            res1 = SearchEngine.search_directory(ws.temp_dir, q1)
            self.assertEqual(len(res1), 1)
            self.assertEqual(res1[0].name, "project_alpha_v1.txt")

            # Regex search
            q2 = SearchQuery(text=r"project_.*_v\d", use_regex=True)
            res2 = SearchEngine.search_directory(ws.temp_dir, q2)
            self.assertEqual(len(res2), 2)

    def test_search_by_category_and_size(self):
        with TempWorkspace() as ws:
            ws.create_file("photo.jpg", "small photo")
            ws.create_file("huge_doc.pdf", "x" * 2000)
            ws.create_file("small_doc.pdf", "x" * 10)

            # Category filter: Documents
            q_cat = SearchQuery(categories={"Documents"})
            res_cat = SearchEngine.search_directory(ws.temp_dir, q_cat)
            self.assertEqual(len(res_cat), 2)

            # Size filter: min 1000 bytes
            q_size = SearchQuery(min_size_bytes=1000)
            res_size = SearchEngine.search_directory(ws.temp_dir, q_size)
            self.assertEqual(len(res_size), 1)
            self.assertEqual(res_size[0].name, "huge_doc.pdf")

    def test_search_by_extension(self):
        with TempWorkspace() as ws:
            ws.create_file("script.py")
            ws.create_file("style.css")
            ws.create_file("markup.html")

            q_ext = SearchQuery(extensions={".py", "css"})
            res_ext = SearchEngine.search_directory(ws.temp_dir, q_ext)
            names = {r.name for r in res_ext}
            self.assertEqual(names, {"script.py", "style.css"})


if __name__ == "__main__":
    unittest.main()
