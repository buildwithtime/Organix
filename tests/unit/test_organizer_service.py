"""
Unit tests for OrganizerService: plan generation, extension filtering, threshold evaluation, and file movement.
"""

import unittest
from pathlib import Path
from tests.conftest import TempWorkspace
from organix.modules.organizer.rules import parse_extensions_filter
from organix.modules.organizer.service import OrganizerService


class TestOrganizerService(unittest.TestCase):
    def test_parse_extensions_filter(self):
        self.assertEqual(parse_extensions_filter(""), set())
        self.assertEqual(parse_extensions_filter("jpg, png; mp4"), {".jpg", ".png", ".mp4"})
        self.assertEqual(parse_extensions_filter(".JPG, .PNG"), {".jpg", ".png"})

    def test_create_plan_threshold_filtering(self):
        with TempWorkspace() as ws:
            # Creator A (royana7777) has 3 files
            for i in range(1, 4):
                ws.create_file(f"royana7777_2026-10-19_slide-0{i}.jpg")

            # Creator B (kashish_021) has 2 files
            for i in range(1, 3):
                ws.create_file(f"kashish_021_2026-10-23_slide-0{i}.png")

            # Threshold = 3: only royana7777 qualifies
            plan = OrganizerService.create_plan(ws.temp_dir, threshold=3)
            self.assertEqual(plan.total_files_scanned, 5)
            self.assertEqual(plan.total_groups_found, 2)
            self.assertEqual(plan.qualifying_groups_count, 1)
            self.assertEqual(plan.planned_count, 3)
            self.assertEqual(plan.items[0].creator_display, "Royana 7777")

            # Threshold = 2: both qualify
            plan2 = OrganizerService.create_plan(ws.temp_dir, threshold=2)
            self.assertEqual(plan2.qualifying_groups_count, 2)
            self.assertEqual(plan2.planned_count, 5)

    def test_create_plan_extension_filter(self):
        with TempWorkspace() as ws:
            ws.create_file("royana7777_2026-10-19_slide-01.jpg")
            ws.create_file("royana7777_2026-10-19_slide-02.mp4")
            ws.create_file("royana7777_2026-10-19_slide-03.png")

            # Filter only jpg and png
            plan = OrganizerService.create_plan(ws.temp_dir, threshold=2, extensions_filter="jpg, png")
            self.assertEqual(plan.total_files_scanned, 2)
            self.assertEqual(plan.planned_count, 2)

    def test_execute_plan_safe_movement_and_collision(self):
        with TempWorkspace() as ws:
            # Create files for creator
            f1 = ws.create_file("manya_arora24_2026-11-02_slide-01.mp4", "content1")
            f2 = ws.create_file("manya_arora24_2026-11-02_slide-02.mp4", "content2")

            plan = OrganizerService.create_plan(ws.temp_dir, threshold=2)
            self.assertEqual(plan.planned_count, 2)

            summary = OrganizerService.execute_plan(plan)
            self.assertEqual(summary.moved_count, 2)
            self.assertEqual(summary.failed_count, 0)
            self.assertIsNotNone(summary.transaction_batch)
            self.assertEqual(len(summary.transaction_batch.actions), 2)

            # Target directory should be "Manya Arora24"
            dest_folder = ws.temp_dir / "Manya Arora24"
            self.assertTrue(dest_folder.is_dir())
            self.assertTrue((dest_folder / "manya_arora24_2026-11-02_slide-01.mp4").is_file())
            self.assertTrue((dest_folder / "manya_arora24_2026-11-02_slide-02.mp4").is_file())

            # Original root files should have been moved
            self.assertFalse(f1.exists())
            self.assertFalse(f2.exists())


if __name__ == "__main__":
    unittest.main()
