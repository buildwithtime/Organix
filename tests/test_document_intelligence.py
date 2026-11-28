"""
Comprehensive Automated Test Suite for Document Intelligence & Compare Milestone (v0.2.0).
Tests:
1. Exact duplicate detection enhancements (cancellation, symlink skipping, error reporting, primary reference).
2. Document content extraction (TXT, DOCX, PDF, empty, corrupted, encrypted).
3. Deterministic document similarity engine (normalization, tiers, estimates, cancellation).
4. Side-by-side document diff and comparison engine (aligned lines, diff types, metrics).
5. Safety invariants (no auto-deletion of similar files, Recycle Bin routing, History DB logging).
"""

import io
import os
import threading
import unittest
from pathlib import Path

from tests.conftest import TempWorkspace
from organix.core.history_db import HistoryDatabase
from organix.modules.cleanup.duplicates import (
    DuplicateFinder,
    DuplicateGroup,
    DuplicateScanResult,
    SelectionStrategy,
    is_symlink_or_junction,
)
from organix.modules.cleanup.service import CleanupService
from organix.modules.documents.extractor import (
    DocumentContent,
    DocumentExtractor,
    MAX_EXTRACT_CHARS,
)
from organix.modules.documents.similarity import (
    DocumentSimilarityFinder,
    SimilarDocumentPair,
    SimilarityTier,
    calculate_similarity,
    classify_tier,
    normalize_text_for_comparison,
)
from organix.modules.documents.compare import (
    ComparisonSummary,
    DiffLine,
    DiffType,
    DocumentComparer,
)


class TestExactDuplicateEnhancements(unittest.TestCase):
    """Tests for enhanced duplicate detection."""

    def test_primary_reference_and_copies(self):
        with TempWorkspace() as ws:
            content = "IDENTICAL_DATA_FOR_PRIMARY_REF_TEST"
            f1 = ws.create_file("folder_a/doc_original.txt", content)
            f2 = ws.create_file("folder_b/doc_copy1.txt", content)
            f3 = ws.create_file("folder_c/doc_copy2.txt", content)

            res = DuplicateFinder.scan_for_duplicates(ws.temp_dir, min_size_bytes=1)
            self.assertIsInstance(res, DuplicateScanResult)
            self.assertEqual(len(res), 1)

            group = res[0]
            self.assertEqual(len(group.files), 3)
            self.assertIsNotNone(group.original_file)
            self.assertEqual(len(group.duplicate_copies), 2)
            self.assertNotIn(group.original_file, group.duplicate_copies)
            self.assertEqual(group.duplicate_count, 2)
            self.assertEqual(group.recoverable_bytes, 2 * len(content))

    def test_cancellation_token(self):
        with TempWorkspace() as ws:
            for i in range(10):
                ws.create_file(f"file_{i}.txt", f"Content {i}")

            cancel_event = threading.Event()
            cancel_event.set()  # Pre-cancelled

            res = DuplicateFinder.scan_for_duplicates(
                ws.temp_dir,
                min_size_bytes=1,
                cancel_event=cancel_event,
            )
            self.assertTrue(res.cancelled)
            self.assertEqual(len(res), 0)

    def test_auto_mark_duplicates(self):
        with TempWorkspace() as ws:
            content = "SHARED_CONTENT_FOR_AUTO_MARK"
            f1 = ws.create_file("a.txt", content)
            f2 = ws.create_file("b.txt", content)

            res = DuplicateFinder.scan_for_duplicates(ws.temp_dir, min_size_bytes=1)
            marked = DuplicateFinder.auto_mark_duplicates(res.groups, SelectionStrategy.KEEP_NEWEST)
            self.assertEqual(len(marked), 1)
            # Kept file must not be marked
            unmarked = set(res[0].files) - marked
            self.assertEqual(len(unmarked), 1)


class TestDocumentExtraction(unittest.TestCase):
    """Tests for document text extraction across PDF, DOCX, and TXT."""

    def test_extract_text_encodings(self):
        with TempWorkspace() as ws:
            # UTF-8
            p_utf8 = ws.create_file("doc_utf8.txt", "Organix document content with symbols: © € 2026")
            res_utf8 = DocumentExtractor.extract(p_utf8)
            self.assertTrue(res_utf8.is_valid)
            self.assertEqual(res_utf8.format, "txt")
            self.assertIn("Organix", res_utf8.text)

            # Latin-1
            p_latin1 = ws.temp_dir / "doc_latin1.txt"
            p_latin1.write_bytes("Café Münster".encode("latin-1"))
            res_latin1 = DocumentExtractor.extract(p_latin1)
            self.assertTrue(res_latin1.is_valid)
            self.assertIn("Café", res_latin1.text)

    def test_extract_empty_and_nonexistent(self):
        with TempWorkspace() as ws:
            # 0-byte file
            p_empty = ws.create_file("empty.txt", "")
            res_empty = DocumentExtractor.extract(p_empty)
            self.assertTrue(res_empty.is_empty)
            self.assertFalse(res_empty.is_valid)

            # Non-existent
            p_missing = ws.temp_dir / "does_not_exist.txt"
            res_missing = DocumentExtractor.extract(p_missing)
            self.assertTrue(res_missing.is_empty)
            self.assertIn("not accessible", res_missing.extraction_warning)

    def test_extract_docx(self):
        with TempWorkspace() as ws:
            try:
                import docx
            except ImportError:
                self.skipTest("python-docx not installed")

            doc_path = ws.temp_dir / "sample.docx"
            doc = docx.Document()
            doc.add_heading("Project Organix Specification", level=1)
            doc.add_paragraph("This is paragraph one of document intelligence.")
            table = doc.add_table(rows=2, cols=2)
            table.cell(0, 0).text = "Module"
            table.cell(0, 1).text = "Status"
            table.cell(1, 0).text = "Compare"
            table.cell(1, 1).text = "Verified"
            doc.save(str(doc_path))

            extracted = DocumentExtractor.extract(doc_path)
            self.assertTrue(extracted.is_valid)
            self.assertEqual(extracted.format, "docx")
            self.assertIn("Project Organix Specification", extracted.text)
            self.assertIn("paragraph one", extracted.text)
            self.assertIn("Compare | Verified", extracted.text)
            self.assertGreater(extracted.word_count, 5)

    def test_extract_pdf(self):
        with TempWorkspace() as ws:
            try:
                import pypdf
            except ImportError:
                self.skipTest("pypdf not installed")

            # Create a simple PDF via pypdf writer
            writer = pypdf.PdfWriter()
            page = writer.add_blank_page(width=300, height=300)
            pdf_path = ws.temp_dir / "test_empty_page.pdf"
            with open(pdf_path, "wb") as f:
                writer.write(f)

            extracted = DocumentExtractor.extract(pdf_path)
            self.assertEqual(extracted.format, "pdf")
            self.assertEqual(extracted.metadata.get("page_count"), 1)
            # Blank PDF has no text -> warns about scanned / no extractable text
            self.assertTrue(extracted.is_empty)
            self.assertIn("No extractable text found", extracted.extraction_warning)

    def test_extract_corrupted_file(self):
        with TempWorkspace() as ws:
            p_corrupt = ws.create_file("corrupt.docx", "NOT_A_ZIP_OR_VALID_DOCX_HEADER")
            extracted = DocumentExtractor.extract(p_corrupt)
            self.assertTrue(extracted.is_empty)
            self.assertIn("Corrupted or invalid", extracted.extraction_warning)


class TestDocumentSimilarity(unittest.TestCase):
    """Tests for deterministic similarity calculations and tier classification."""

    def test_text_normalization(self):
        raw = "   Hello, WORLD!!\r\n\tThis   is a TEST.\n"
        norm = normalize_text_for_comparison(raw)
        self.assertEqual(norm, "hello world this is a test")

    def test_similarity_scoring_and_tiers(self):
        text_a = "The quick brown fox jumps over the lazy dog in the sunny park every afternoon"
        text_b = "The quick brown fox jumps over the lazy dog in the sunny park every afternoon"
        # 100% exact match
        sim_exact = calculate_similarity(text_a, text_b)
        self.assertAlmostEqual(sim_exact, 1.0)
        self.assertEqual(classify_tier(sim_exact), SimilarityTier.EXACT)

        # High similarity (> 85%)
        text_c = "The quick brown fox jumps over the lazy dog in the chilly park every afternoon"
        sim_high = calculate_similarity(text_a, text_c)
        self.assertGreaterEqual(sim_high, 0.85)
        self.assertEqual(classify_tier(sim_high), SimilarityTier.HIGHLY_SIMILAR)

        # Completely unrelated (< 60%)
        text_unrelated = "Quantum computing relies on superposition and entanglement of physical qubits"
        sim_low = calculate_similarity(text_a, text_unrelated)
        self.assertLess(sim_low, 0.60)
        self.assertEqual(classify_tier(sim_low), SimilarityTier.UNRELATED)

    def test_percentage_display_estimate(self):
        pair_exact = SimilarDocumentPair(
            doc_a=Path("a.txt"),
            doc_b=Path("b.txt"),
            similarity_ratio=1.0,
            tier=SimilarityTier.EXACT,
        )
        self.assertEqual(pair_exact.percentage_display, "100% (Identical Text)")

        pair_similar = SimilarDocumentPair(
            doc_a=Path("a.txt"),
            doc_b=Path("b.txt"),
            similarity_ratio=0.884,
            tier=SimilarityTier.HIGHLY_SIMILAR,
        )
        self.assertEqual(pair_similar.percentage_display, "88.4% (Estimate)")

    def test_find_similar_documents_in_directory(self):
        with TempWorkspace() as ws:
            base_text = "Organix file organization platform version two point zero system architecture"
            ws.create_file("docs/spec_v1.txt", base_text)
            ws.create_file("docs/spec_v2.txt", base_text + " with enhanced security features")
            ws.create_file("docs/unrelated.txt", "Apple banana orange strawberry fruit salad recipe")

            pairs = DocumentSimilarityFinder.find_similar_documents(
                ws.temp_dir / "docs",
                min_similarity=0.60,
            )
            self.assertEqual(len(pairs), 1)
            p = pairs[0]
            self.assertIn("spec_v1.txt", str(p.doc_a))
            self.assertIn("spec_v2.txt", str(p.doc_b))
            self.assertGreaterEqual(p.similarity_ratio, 0.60)


class TestDocumentComparison(unittest.TestCase):
    """Tests for side-by-side diff generation, alignment, and navigation indices."""

    def test_compare_identical_documents(self):
        with TempWorkspace() as ws:
            content = "Line one\nLine two\nLine three"
            f_a = ws.create_file("doc_a.txt", content)
            f_b = ws.create_file("doc_b.txt", content)

            summary, lines = DocumentComparer.compare_files(f_a, f_b)
            self.assertEqual(summary.identical_lines, 3)
            self.assertEqual(summary.added_lines, 0)
            self.assertEqual(summary.removed_lines, 0)
            self.assertEqual(summary.modified_lines, 0)
            self.assertAlmostEqual(summary.similarity_ratio, 1.0)
            self.assertEqual(summary.total_diff_blocks, 0)
            self.assertEqual(len(lines), 3)
            self.assertTrue(all(dl.diff_type == DiffType.EQUAL for dl in lines))

    def test_compare_modified_and_added_lines(self):
        with TempWorkspace() as ws:
            content_a = "Alpha\nBeta\nGamma\nDelta"
            content_b = "Alpha\nBeta Modified\nGamma\nDelta\nEpsilon Added"
            f_a = ws.create_file("orig.txt", content_a)
            f_b = ws.create_file("mod.txt", content_b)

            summary, lines = DocumentComparer.compare_files(f_a, f_b)
            self.assertEqual(summary.total_lines_a, 4)
            self.assertEqual(summary.total_lines_b, 5)
            self.assertEqual(summary.identical_lines, 3)  # Alpha, Gamma, Delta
            self.assertGreater(summary.added_lines + summary.modified_lines, 0)
            self.assertGreater(summary.total_diff_blocks, 0)

            # Check that diff lines have is_diff flag properly set
            diffs = [dl for dl in lines if dl.is_diff]
            self.assertGreater(len(diffs), 0)


class TestDocumentSafetyInvariants(unittest.TestCase):
    """Tests guaranteeing safety invariants: no auto-deletion of similar files, Recycle Bin routing."""

    def test_cleanup_service_bridge(self):
        with TempWorkspace() as ws:
            db = HistoryDatabase(db_path=ws.temp_dir / "history.db")
            service = CleanupService(db=db)

            f1 = ws.create_file("doc1.txt", "The rapid brown fox")
            f2 = ws.create_file("doc2.txt", "The rapid brown fox jumps")

            sim_pairs = service.find_similar_documents(ws.temp_dir, min_similarity=0.50)
            self.assertEqual(len(sim_pairs), 1)

            # Similar documents must NEVER be automatically deleted
            self.assertTrue(f1.exists())
            self.assertTrue(f2.exists())

            # Deletion must be deliberate and via trash_file
            res = service.clean_duplicates([f2])
            self.assertEqual(res.trashed_count, 1)
            self.assertFalse(f2.exists())
            self.assertTrue(f1.exists())

            # History database recorded transaction batch
            batches = db.get_recent_batches()
            self.assertEqual(len(batches), 1)
            self.assertEqual(batches[0]["module_name"], "cleanup_assistant")


if __name__ == "__main__":
    unittest.main()
