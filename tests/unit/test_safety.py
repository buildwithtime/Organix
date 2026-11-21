"""
Unit tests for Organix safety utilities (collision avoidance, path sanitization).
"""

import os
import unittest
from pathlib import Path
from tests.conftest import TempWorkspace
from organix.core.safety import safe_folder_name, unique_destination, is_safe_to_traverse


class TestSafetyUtilities(unittest.TestCase):
    def test_unique_destination_no_collision(self):
        with TempWorkspace() as workspace:
            target = workspace / "sample.txt"
            # Target does not exist, so destination should be returned unchanged
            self.assertEqual(unique_destination(target), target)

    def test_unique_destination_incremental_resolution(self):
        with TempWorkspace() as workspace:
            f0 = workspace.create_file("photo.jpg")
            # f0 exists, next should be "photo (1).jpg"
            dest1 = unique_destination(f0)
            self.assertEqual(dest1.name, "photo (1).jpg")

            # Create photo (1).jpg
            workspace.create_file("photo (1).jpg")
            dest2 = unique_destination(f0)
            self.assertEqual(dest2.name, "photo (2).jpg")

    def test_windows_reserved_names_sanitization(self):
        # Reserved DOS device names should be safely wrapped
        self.assertEqual(safe_folder_name("CON"), "_CON_")
        self.assertEqual(safe_folder_name("prn"), "_prn_")
        self.assertEqual(safe_folder_name("NUL"), "_NUL_")
        self.assertEqual(safe_folder_name("aux.txt"), "_aux.txt_")

    def test_is_safe_to_traverse(self):
        with TempWorkspace() as workspace:
            real_file = workspace.create_file("regular.txt")
            self.assertTrue(is_safe_to_traverse(real_file))
            self.assertFalse(is_safe_to_traverse(workspace / "non_existent.txt"))


if __name__ == "__main__":
    unittest.main()
