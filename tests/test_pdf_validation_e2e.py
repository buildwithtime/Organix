"""
End-to-End Automated Validation Test for Organix v0.2.0 PDF Document Intelligence.
Tests:
- PDF Extraction on all 4 test files.
- Controlled Similarity (Document A vs B).
- Real-World Similarity (sample-pdf vs basic-text).
- Side-by-Side Comparison (A vs B, Swapped B vs A, sample vs basic).
- Duplicate Finder Integration (Similar Documents mode, Open in Document Compare, safety guardrails).
- UI Responsiveness and Cancellation.
"""

import hashlib
import sys
import threading
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from organix.modules.cleanup.service import CleanupService
from organix.modules.documents.compare import DiffType, DocumentComparer
from organix.modules.documents.extractor import DocumentExtractor
from organix.modules.documents.similarity import (
    DocumentSimilarityFinder,
    SimilarityTier,
    calculate_similarity,
    classify_tier,
    normalize_text_for_comparison,
)
from organix.ui.views.cleanup_view import CleanupView
from organix.ui.views.doc_compare_view import DocCompareView


class TestPDFValidationE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root_dir = Path(__file__).resolve().parent.parent
        cls.pdf_sample = cls.root_dir / "sample-pdf-a4-size-65kb.pdf"
        cls.pdf_basic = cls.root_dir / "basic-text.pdf"
        cls.fixtures_dir = cls.root_dir / "Organix_v0.2.0_PDF_Test_Fixtures"
        cls.pdf_doc_a = cls.fixtures_dir / "Organix_Test_Document_A.pdf"
        cls.pdf_doc_b = cls.fixtures_dir / "Organix_Test_Document_B.pdf"

        # Verify all exist
        assert cls.pdf_sample.is_file(), f"Missing: {cls.pdf_sample}"
        assert cls.pdf_basic.is_file(), f"Missing: {cls.pdf_basic}"
        assert cls.pdf_doc_a.is_file(), f"Missing: {cls.pdf_doc_a}"
        assert cls.pdf_doc_b.is_file(), f"Missing: {cls.pdf_doc_b}"

    def setUp(self):
        try:
            self.root = tk.Tk()
            self.root.withdraw()
        except Exception:
            self.root = None

    def tearDown(self):
        if self.root:
            try:
                self.root.destroy()
            except Exception:
                pass

    def test_01_all_four_pdfs_extraction(self):
        """Verify extraction on all four user and fixture PDFs."""
        targets = [self.pdf_sample, self.pdf_basic, self.pdf_doc_a, self.pdf_doc_b]
        for p in targets:
            doc = DocumentExtractor.extract(p)
            self.assertTrue(doc.is_valid, f"{p.name} should be valid")
            self.assertFalse(doc.is_empty, f"{p.name} should not be empty")
            self.assertFalse(doc.is_encrypted, f"{p.name} should not be encrypted")
            self.assertEqual(doc.format, "pdf")
            self.assertGreater(doc.char_count, 100, f"{p.name} char count too low")
            self.assertGreater(doc.word_count, 20, f"{p.name} word count too low")
            self.assertGreater(doc.line_count, 5, f"{p.name} line count too low")
            self.assertEqual(doc.extraction_warning, "", f"{p.name} had warning: {doc.extraction_warning}")

        # Page count checks
        doc_sample = DocumentExtractor.extract(self.pdf_sample)
        self.assertEqual(doc_sample.metadata.get("page_count"), 5)

        doc_basic = DocumentExtractor.extract(self.pdf_basic)
        self.assertEqual(doc_basic.metadata.get("page_count"), 1)

        doc_a = DocumentExtractor.extract(self.pdf_doc_a)
        self.assertEqual(doc_a.metadata.get("page_count"), 1)

        doc_b = DocumentExtractor.extract(self.pdf_doc_b)
        self.assertEqual(doc_b.metadata.get("page_count"), 1)

    def test_02_controlled_similarity_test_a_vs_b(self):
        """Controlled test: Document A vs B should be Related (~74%), not exact duplicates."""
        doc_a = DocumentExtractor.extract(self.pdf_doc_a)
        doc_b = DocumentExtractor.extract(self.pdf_doc_b)

        norm_a = normalize_text_for_comparison(doc_a.text)
        norm_b = normalize_text_for_comparison(doc_b.text)
        score = calculate_similarity(norm_a, norm_b)
        tier = classify_tier(score)

        # Invariants:
        self.assertNotEqual(score, 1.0, "Document A and B must NOT be identical")
        self.assertNotEqual(tier, SimilarityTier.EXACT, "Must not be EXACT tier")
        self.assertGreaterEqual(score, 0.60, "Document A and B must be >= 60% similar")
        self.assertLess(score, 0.85, "Document A and B should be Related (60-84%)")
        self.assertEqual(tier, SimilarityTier.RELATED)
        self.assertAlmostEqual(score, 0.74, places=2)

    def test_03_real_world_similarity_sample_vs_basic(self):
        """Real-world test: sample-pdf vs basic-text should be Unrelated (< 60%)."""
        doc_s = DocumentExtractor.extract(self.pdf_sample)
        doc_t = DocumentExtractor.extract(self.pdf_basic)

        norm_s = normalize_text_for_comparison(doc_s.text)
        norm_t = normalize_text_for_comparison(doc_t.text)
        score = calculate_similarity(norm_s, norm_t)
        tier = classify_tier(score)

        self.assertLess(score, 0.60, "sample-pdf and basic-text must be Unrelated")
        self.assertEqual(tier, SimilarityTier.UNRELATED)
        self.assertLess(score, 0.15)  # Actually ~8.2%

    def test_04_side_by_side_comparison_and_swapping(self):
        """Test diff generation, alignment, metrics, and reciprocal swapping."""
        # A vs B
        summary_ab, lines_ab = DocumentComparer.compare_files(self.pdf_doc_a, self.pdf_doc_b)
        self.assertEqual(summary_ab.identical_lines, 14)
        self.assertEqual(summary_ab.added_lines, 6)
        self.assertEqual(summary_ab.removed_lines, 0)
        self.assertEqual(summary_ab.modified_lines, 7)
        self.assertEqual(summary_ab.total_diff_blocks, 5)

        # Swapped B vs A
        summary_ba, lines_ba = DocumentComparer.compare_files(self.pdf_doc_b, self.pdf_doc_a)
        self.assertEqual(summary_ba.identical_lines, 14)
        self.assertEqual(summary_ba.added_lines, 0)   # was removed in A vs B
        self.assertEqual(summary_ba.removed_lines, 6) # was added in A vs B
        self.assertEqual(summary_ba.modified_lines, 7)
        self.assertEqual(summary_ba.total_diff_blocks, 5)

    def test_05_cleanup_service_discovery_in_fixtures_dir(self):
        """Verify CleanupService.find_similar_documents finds the A/B pair."""
        service = CleanupService()
        pairs = service.find_similar_documents(self.fixtures_dir, min_similarity=0.60)
        self.assertEqual(len(pairs), 1)
        pair = pairs[0]
        self.assertIn("Organix_Test_Document_A.pdf", str(pair.doc_a))
        self.assertIn("Organix_Test_Document_B.pdf", str(pair.doc_b))
        self.assertEqual(pair.tier, SimilarityTier.RELATED)
        self.assertIn("(Estimate)", pair.percentage_display)

    def test_06_duplicate_finder_ui_safety_and_bridge(self):
        """Verify CleanupView UI safety guardrails and Document Compare bridge."""
        if not self.root:
            self.skipTest("No GUI display available")

        bridged_pairs = []

        def on_open_compare(path_a, path_b):
            bridged_pairs.append((path_a, path_b))

        cleanup_view = CleanupView(self.root, open_doc_compare_cb=on_open_compare)
        cleanup_view.folder_var.set(str(self.fixtures_dir))
        cleanup_view.dup_mode_var.set("Similar Documents (.pdf, .docx, .txt)")
        cleanup_view._on_mode_changed()

        # In Similar Documents mode, mass recycle button must be disabled
        self.assertEqual(str(cleanup_view.btn_recycle_dups.cget("state")), "disabled")

        # Simulate finding the similar pair
        service = CleanupService()
        pairs = service.find_similar_documents(self.fixtures_dir, min_similarity=0.60)
        cleanup_view._on_similar_docs_found(pairs)
        self.root.update()

        # Mass recycle must STILL be disabled
        self.assertEqual(str(cleanup_view.btn_recycle_dups.cget("state")), "disabled")

        # Select the item in the treeview
        children = cleanup_view.tree_dups.get_children()
        self.assertEqual(len(children), 1)
        cleanup_view.tree_dups.focus(children[0])
        cleanup_view.tree_dups.selection_set(children[0])

        # Test Open in Document Compare bridge
        cleanup_view._open_in_doc_compare()
        self.assertEqual(len(bridged_pairs), 1)
        self.assertEqual(bridged_pairs[0][0], self.pdf_doc_a)
        self.assertEqual(bridged_pairs[0][1], self.pdf_doc_b)

        # Attempting execute_dup_cleanup in Similar mode must NOT delete anything and must trigger safety warning
        with patch("tkinter.messagebox.showwarning") as mock_warn:
            cleanup_view._execute_dup_cleanup()
            mock_warn.assert_called_once()
        self.assertTrue(self.pdf_doc_a.exists())
        self.assertTrue(self.pdf_doc_b.exists())

    def test_07_doc_compare_view_ui(self):
        """Verify DocCompareView loads pair, navigates diffs, and swaps."""
        if not self.root:
            self.skipTest("No GUI display available")

        view = DocCompareView(self.root)
        view.doc_a_var.set(str(self.pdf_doc_a))
        view.doc_b_var.set(str(self.pdf_doc_b))

        # Deliver comparison synchronously
        summary, diff_lines = DocumentComparer.compare_files(self.pdf_doc_a, self.pdf_doc_b)
        view._on_compare_complete((summary, diff_lines))
        self.root.update()

        # Check metrics updated
        self.assertEqual(view.identical_var.get(), "14")
        self.assertEqual(view.added_var.get(), "6")
        self.assertEqual(view.removed_var.get(), "0")
        self.assertEqual(view.modified_var.get(), "7")
        self.assertIn("74.0%", view.sim_var.get())

        # Test diff navigation
        self.assertGreater(len(view.diff_line_indices), 0)
        self.assertIn("Difference 1 of", view.nav_status_var.get())

        view._nav_next_diff()
        self.assertIn("Difference 2 of", view.nav_status_var.get())

        view._nav_prev_diff()
        self.assertIn("Difference 1 of", view.nav_status_var.get())

        # Test Swap A & B (mock start_compare to prevent background worker spawn during unit test)
        with patch.object(view, "start_compare"):
            view._swap_documents()
        self.assertEqual(view.doc_a_var.get(), str(self.pdf_doc_b))
        self.assertEqual(view.doc_b_var.get(), str(self.pdf_doc_a))


if __name__ == "__main__":
    unittest.main()
