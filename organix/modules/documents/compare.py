"""
Document Comparison Engine for Organix.
Generates line-by-line unified and side-by-side textual diffs with
precise change highlighting (added, removed, modified, equal).
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional

from organix.modules.documents.extractor import DocumentContent, DocumentExtractor
from organix.modules.documents.similarity import calculate_similarity, normalize_text_for_comparison


class DiffType(str, Enum):
    EQUAL = "EQUAL"
    ADDED = "ADDED"
    REMOVED = "REMOVED"
    MODIFIED = "MODIFIED"


@dataclass
class DiffLine:
    """A pair of aligned lines for side-by-side display."""
    line_num_a: Optional[int]
    text_a: str
    line_num_b: Optional[int]
    text_b: str
    diff_type: DiffType
    is_diff: bool = False

    def __post_init__(self):
        self.is_diff = self.diff_type != DiffType.EQUAL


@dataclass
class ComparisonSummary:
    """High-level metrics for document comparison."""
    doc_a_path: Path
    doc_b_path: Path
    doc_a_name: str
    doc_b_name: str
    total_lines_a: int
    total_lines_b: int
    identical_lines: int
    added_lines: int
    removed_lines: int
    modified_lines: int
    similarity_ratio: float
    total_diff_blocks: int = 0

    @property
    def similarity_percentage(self) -> str:
        pct = round(self.similarity_ratio * 100, 1)
        if pct == 100.0:
            return "100% (Identical)"
        return f"{pct}% (Estimate)"


class DocumentComparer:
    """
    Compares two documents and produces aligned side-by-side diff lines
    along with comparison metrics.
    """

    @classmethod
    def compare_files(
        cls,
        path_a: Path | str,
        path_b: Path | str,
    ) -> tuple[ComparisonSummary, list[DiffLine]]:
        p_a = Path(path_a).resolve()
        p_b = Path(path_b).resolve()

        content_a = DocumentExtractor.extract(p_a)
        content_b = DocumentExtractor.extract(p_b)

        return cls.compare_contents(content_a, content_b)

    @classmethod
    def compare_contents(
        cls,
        content_a: DocumentContent,
        content_b: DocumentContent,
    ) -> tuple[ComparisonSummary, list[DiffLine]]:
        lines_a = content_a.text.splitlines()
        lines_b = content_b.text.splitlines()

        norm_a = normalize_text_for_comparison(content_a.text)
        norm_b = normalize_text_for_comparison(content_b.text)
        similarity = calculate_similarity(norm_a, norm_b)

        matcher = difflib.SequenceMatcher(None, lines_a, lines_b, autojunk=False)

        aligned_lines: list[DiffLine] = []
        identical_count = 0
        added_count = 0
        removed_count = 0
        modified_count = 0
        diff_block_count = 0

        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                for offset in range(i2 - i1):
                    la = lines_a[i1 + offset]
                    lb = lines_b[j1 + offset]
                    aligned_lines.append(
                        DiffLine(
                            line_num_a=i1 + offset + 1,
                            text_a=la,
                            line_num_b=j1 + offset + 1,
                            text_b=lb,
                            diff_type=DiffType.EQUAL,
                        )
                    )
                    identical_count += 1

            elif tag == "replace":
                diff_block_count += 1
                len_a = i2 - i1
                len_b = j2 - j1
                max_len = max(len_a, len_b)
                for offset in range(max_len):
                    idx_a = i1 + offset if offset < len_a else None
                    idx_b = j1 + offset if offset < len_b else None
                    txt_a = lines_a[idx_a] if idx_a is not None else ""
                    txt_b = lines_b[idx_b] if idx_b is not None else ""

                    if idx_a is not None and idx_b is not None:
                        d_type = DiffType.MODIFIED
                        modified_count += 1
                    elif idx_a is not None:
                        d_type = DiffType.REMOVED
                        removed_count += 1
                    else:
                        d_type = DiffType.ADDED
                        added_count += 1

                    aligned_lines.append(
                        DiffLine(
                            line_num_a=idx_a + 1 if idx_a is not None else None,
                            text_a=txt_a,
                            line_num_b=idx_b + 1 if idx_b is not None else None,
                            text_b=txt_b,
                            diff_type=d_type,
                        )
                    )

            elif tag == "delete":
                diff_block_count += 1
                for offset in range(i2 - i1):
                    idx_a = i1 + offset
                    aligned_lines.append(
                        DiffLine(
                            line_num_a=idx_a + 1,
                            text_a=lines_a[idx_a],
                            line_num_b=None,
                            text_b="",
                            diff_type=DiffType.REMOVED,
                        )
                    )
                    removed_count += 1

            elif tag == "insert":
                diff_block_count += 1
                for offset in range(j2 - j1):
                    idx_b = j1 + offset
                    aligned_lines.append(
                        DiffLine(
                            line_num_a=None,
                            text_a="",
                            line_num_b=idx_b + 1,
                            text_b=lines_b[idx_b],
                            diff_type=DiffType.ADDED,
                        )
                    )
                    added_count += 1

        summary = ComparisonSummary(
            doc_a_path=content_a.path,
            doc_b_path=content_b.path,
            doc_a_name=content_a.path.name,
            doc_b_name=content_b.path.name,
            total_lines_a=len(lines_a),
            total_lines_b=len(lines_b),
            identical_lines=identical_count,
            added_lines=added_count,
            removed_lines=removed_count,
            modified_lines=modified_count,
            similarity_ratio=similarity,
            total_diff_blocks=diff_block_count,
        )

        return summary, aligned_lines
