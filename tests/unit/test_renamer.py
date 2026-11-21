"""
Unit tests for Bulk Renamer rules, collision detection, and execution.
"""

import unittest
from pathlib import Path
from tests.conftest import TempWorkspace
from organix.core.history_db import HistoryDatabase
from organix.modules.renamer.rules import (
    CaseMode,
    RenameMode,
    RenameRule,
    transform_filename,
)
from organix.modules.renamer.service import RenamerService


class TestRenamer(unittest.TestCase):
    def test_transform_find_replace(self):
        rule = RenameRule(mode=RenameMode.FIND_REPLACE, find_text="old", replace_text="new")
        self.assertEqual(transform_filename("my_old_file.txt", [rule]), "my_new_file.txt")

    def test_transform_prefix_suffix(self):
        rule = RenameRule(mode=RenameMode.PREFIX_SUFFIX, prefix="IMG_", suffix="_v2")
        self.assertEqual(transform_filename("photo.jpg", [rule]), "IMG_photo_v2.jpg")

    def test_transform_case_mode(self):
        r_title = RenameRule(mode=RenameMode.CHANGE_CASE, case_mode=CaseMode.TITLE_CASE)
        self.assertEqual(transform_filename("hello_world_doc.pdf", [r_title]), "Hello_World_Doc.pdf")

        r_upper = RenameRule(mode=RenameMode.CHANGE_CASE, case_mode=CaseMode.UPPERCASE)
        self.assertEqual(transform_filename("report.docx", [r_upper]), "REPORT.docx")

        r_lower = RenameRule(mode=RenameMode.CHANGE_CASE, case_mode=CaseMode.LOWERCASE)
        self.assertEqual(transform_filename("FINAL_REPORT.TXT", [r_lower]), "final_report.TXT")

    def test_transform_numbering(self):
        rule = RenameRule(mode=RenameMode.NUMBERING, seq_prefix="Doc_", padding=3, keep_original_name=False)
        self.assertEqual(transform_filename("arbitrary_name.pdf", [rule], sequence_index=5), "Doc_005.pdf")

    def test_collision_detection_duplicate_in_batch(self):
        with TempWorkspace() as ws:
            # Two different files
            ws.create_file("alpha.txt")
            ws.create_file("beta.txt")

            # Rule that turns all names into the exact same name
            rule = RenameRule(mode=RenameMode.FIND_REPLACE, find_text=".*", replace_text="constant", use_regex=True)
            plan = RenamerService.generate_plan(ws.temp_dir, [rule])

            self.assertTrue(plan.has_collisions)
            self.assertFalse(plan.is_safe_to_execute)

    def test_collision_detection_file_exists_on_disk(self):
        with TempWorkspace() as ws:
            ws.create_file("source.txt")
            ws.create_file("target.txt")  # target already exists!

            # Rename source.txt -> target.txt
            rule = RenameRule(mode=RenameMode.FIND_REPLACE, find_text="source", replace_text="target")
            plan = RenamerService.generate_plan(ws.temp_dir, [rule])

            self.assertTrue(plan.has_collisions)
            self.assertFalse(plan.is_safe_to_execute)

    def test_successful_rename_execution(self):
        with TempWorkspace() as ws:
            db = HistoryDatabase(db_path=ws.temp_dir / "history.db")
            ws.create_file("doc1.txt", "content1")
            ws.create_file("doc2.txt", "content2")

            rule = RenameRule(mode=RenameMode.PREFIX_SUFFIX, prefix="PROJECT_")
            plan = RenamerService.generate_plan(ws.temp_dir, [rule])
            self.assertTrue(plan.is_safe_to_execute)

            res = RenamerService.execute_plan(plan, db=db)
            self.assertEqual(res.renamed_count, 2)
            self.assertEqual(res.failed_count, 0)
            self.assertFalse(res.auto_rolled_back)

            self.assertTrue((ws.temp_dir / "PROJECT_doc1.txt").exists())
            self.assertTrue((ws.temp_dir / "PROJECT_doc2.txt").exists())
            self.assertFalse((ws.temp_dir / "doc1.txt").exists())


if __name__ == "__main__":
    unittest.main()
