"""
Unit tests for FolderMonitorService and AutomationProfile rules.
"""

import time
import unittest
from pathlib import Path
from tests.conftest import TempWorkspace
from organix.core.history_db import HistoryDatabase
from organix.modules.monitor.profiles import AutomationProfile, AutomationRule
from organix.modules.monitor.service import FolderMonitorService


class TestFolderMonitor(unittest.TestCase):
    def test_automation_rule_pattern_matching(self):
        r_img = AutomationRule("r1", "Images", "*.jpg, *.png", "Images", True)
        self.assertTrue(r_img.matches("photo.jpg"))
        self.assertTrue(r_img.matches("SCREENSHOT.PNG"))
        self.assertFalse(r_img.matches("document.pdf"))

        r_disabled = AutomationRule("r2", "Docs", "*.pdf", "Docs", False)
        self.assertFalse(r_disabled.matches("file.pdf"))

    def test_monitor_service_lifecycle_and_detection(self):
        with TempWorkspace() as ws:
            db = HistoryDatabase(db_path=ws.temp_dir / "history.db")
            service = FolderMonitorService(db=db)

            watch_dir = ws.temp_dir / "watch"
            watch_dir.mkdir()

            rule = AutomationRule("r-docs", "Docs", "*.pdf", "Documents", True)
            profile = AutomationProfile(
                profile_id="p-test",
                profile_name="Test Profile",
                watch_folder=watch_dir,
                rules=[rule],
                poll_interval_seconds=1,
                auto_execute=True,
            )

            # 1. Start monitor
            service.start(profile)
            self.assertTrue(service.is_running())
            self.assertFalse(service.is_paused())

            # 2. Add a new matching file
            time.sleep(0.5)
            new_file = watch_dir / "invoice_123.pdf"
            new_file.write_text("dummy pdf content", encoding="utf-8")

            # Allow 1 polling cycle to detect and move
            time.sleep(1.8)

            # 3. Verify file was moved to 'Documents' subfolder
            target_dest = watch_dir / "Documents" / "invoice_123.pdf"
            self.assertTrue(target_dest.exists(), "File should have been moved into 'Documents' subfolder")
            self.assertFalse(new_file.exists(), "Original file should no longer be in root watch directory")

            # 4. Pause and resume
            service.pause()
            self.assertTrue(service.is_paused())
            service.resume()
            self.assertFalse(service.is_paused())

            # 5. Stop monitor
            service.stop()
            self.assertFalse(service.is_running())


if __name__ == "__main__":
    unittest.main()
