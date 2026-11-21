"""
Unit tests for AppSettings persistence, serialization, and default values.
"""

import unittest
from pathlib import Path
from tests.conftest import TempWorkspace
from organix.core.settings import AppSettings


class TestAppSettings(unittest.TestCase):
    def test_default_values(self):
        s = AppSettings()
        self.assertEqual(s.default_creator_threshold, 5)
        self.assertTrue(s.confirm_before_move)
        self.assertTrue(s.confirm_before_recycle)
        self.assertTrue(s.auto_resolve_collision)
        self.assertIn(".git", s.exclusions)

    def test_save_and_load_roundtrip(self):
        with TempWorkspace() as ws:
            cfg_path = ws.temp_dir / "custom_settings.json"
            s1 = AppSettings(
                theme="clam",
                default_creator_threshold=8,
                cleanup_age_threshold_days=45,
                exclusions=[".git", "custom_folder"],
            )
            s1.save(cfg_path)

            self.assertTrue(cfg_path.is_file())

            s2 = AppSettings.load(cfg_path)
            self.assertEqual(s2.theme, "clam")
            self.assertEqual(s2.default_creator_threshold, 8)
            self.assertEqual(s2.cleanup_age_threshold_days, 45)
            self.assertEqual(s2.exclusions, [".git", "custom_folder"])


if __name__ == "__main__":
    unittest.main()
