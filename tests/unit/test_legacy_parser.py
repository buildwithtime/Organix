"""
Unit tests validating that the extracted parser produces results 100% identical
to the legacy implementation in original/file_organizer_v2_2.py.
"""

import unittest
from organix.modules.organizer.parser import (
    creator_name,
    display_creator_name,
    safe_folder_name,
    COMMON_SURNAME_ENDINGS,
)


class TestLegacyParserParity(unittest.TestCase):
    def test_creator_name_date_marker(self):
        # Examples directly from original/file_organizer_v2_2.py docstring
        self.assertEqual(
            creator_name("royana7777_2026-10-19_Dequc0QIC7g_slide-01.jpg"),
            "royana7777"
        )
        self.assertEqual(
            creator_name("manya_arora24_2026-11-02_DfPv_slide-02.mp4"),
            "manya_arora24"
        )
        self.assertEqual(
            creator_name("kashish_021_2026-10-23_De1f_slide-03.png"),
            "kashish_021"
        )

    def test_creator_name_id_marker(self):
        self.assertEqual(
            creator_name("johndoe_1734567890_extra_info.png"),
            "johndoe"
        )

    def test_creator_name_no_marker(self):
        self.assertEqual(
            creator_name("plain_user_video.mp4"),
            "plain_user_video"
        )

    def test_creator_name_stripping_and_fallback(self):
        self.assertEqual(creator_name(" ._2026-10-19_file.jpg"), "Unknown")
        self.assertEqual(creator_name(""), "Unknown")

    def test_display_creator_name_delimiters(self):
        # "manya_arora24" splits on '_' into ['manya', 'arora24'] -> "Manya Arora24" in legacy code
        self.assertEqual(display_creator_name("manya_arora24"), "Manya Arora24")
        self.assertEqual(display_creator_name("kashish.021"), "Kashish 021")
        self.assertEqual(display_creator_name("user-name-test"), "User Name Test")

    def test_display_creator_name_camel_case(self):
        self.assertEqual(display_creator_name("JohnSmith"), "John Smith")
        self.assertEqual(display_creator_name("SuperCoder99"), "Super Coder 99")

    def test_display_creator_name_concatenated_surname(self):
        # Matches surname from COMMON_SURNAME_ENDINGS
        self.assertEqual(display_creator_name("aashritamalhotra"), "Aashrita Malhotra")
        self.assertEqual(display_creator_name("rohitpanwar"), "Rohit Panwar")
        self.assertEqual(display_creator_name("priyasharma"), "Priya Sharma")

    def test_display_creator_name_unknown(self):
        self.assertEqual(display_creator_name(""), "Unknown")
        self.assertEqual(display_creator_name(" ._ "), "Unknown")

    def test_safe_folder_name_illegal_chars(self):
        self.assertEqual(safe_folder_name('Test: <Name> / "Folder" | ? *'), "Test_ _Name_ _ _Folder_ _ _ _")
        self.assertEqual(safe_folder_name("Normal Folder Name"), "Normal Folder Name")
        self.assertEqual(safe_folder_name("Trailing Dot."), "Trailing Dot")
        self.assertEqual(safe_folder_name("   "), "Unknown")


if __name__ == "__main__":
    unittest.main()
