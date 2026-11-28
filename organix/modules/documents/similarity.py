"""
Deterministic Document Similarity Engine for Organix.
Performs normalized text tokenization, shingle overlap, and SequenceMatcher scoring.
All similarity percentages are explicitly labeled as estimates.
"""

from __future__ import annotations

import difflib
import os
import re
import string
import threading
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable, Optional

from organix.modules.cleanup.duplicates import is_symlink_or_junction
from organix.modules.documents.extractor import DocumentContent, DocumentExtractor


class SimilarityTier(str, Enum):
    EXACT = "Exact"                  # 100%
    HIGHLY_SIMILAR = "Highly Similar" # 85% - 99%
    RELATED = "Related"              # 60% - 84%
    UNRELATED = "Unrelated"          # < 60%


@dataclass
class SimilarDocumentPair:
    """Pair of documents with calculated similarity metric."""
    doc_a: Path
    doc_b: Path
    similarity_ratio: float
    tier: SimilarityTier
    diff_summary: str = ""
    char_count_diff: int = 0
    format_a: str = ""
    format_b: str = ""

    @property
    def percentage_display(self) -> str:
        """Formatted display string explicitly marking ratio as estimate."""
        pct = round(self.similarity_ratio * 100, 1)
        if pct == 100.0:
            return "100% (Identical Text)"
        return f"{pct}% (Estimate)"


@dataclass
class SimilarityGroup:
    """A primary document reference grouped with its similar counterparts."""
    group_id: str
    primary_doc: Path
    items: list[tuple[Path, float, SimilarityTier]] = field(default_factory=list)

    @property
    def max_similarity(self) -> float:
        return max((ratio for _, ratio, _ in self.items), default=0.0)


def normalize_text_for_comparison(text: str) -> str:
    """
    Deterministic normalization:
    - Lowercase
    - Normalize unicode spaces / whitespace collapse
    - Remove superfluous punctuation while preserving word boundaries
    """
    if not text:
        return ""
    # Lowercase
    t = text.lower()
    # Normalize newline styles
    t = t.replace("\r\n", "\n").replace("\r", "\n")
    # Replace non-alphanumeric punctuation with spaces
    trans = str.maketrans(string.punctuation, " " * len(string.punctuation))
    t = t.translate(trans)
    # Collapse multiple whitespaces
    t = re.sub(r"\s+", " ", t).strip()
    return t


def compute_quick_jaccard(tokens_a: set[str], tokens_b: set[str]) -> float:
    """Fast Jaccard set similarity to quickly filter out unrelated documents."""
    if not tokens_a or not tokens_b:
        return 0.0
    intersection = len(tokens_a.intersection(tokens_b))
    union = len(tokens_a.union(tokens_b))
    return intersection / union if union > 0 else 0.0


def calculate_similarity(norm_a: str, norm_b: str) -> float:
    """
    Calculates deterministic similarity ratio between two normalized texts.
    Uses SequenceMatcher ratio on words or tokens.
    """
    if norm_a == norm_b:
        return 1.0
    if not norm_a or not norm_b:
        return 0.0

    len_a, len_b = len(norm_a), len(norm_b)
    # Length ratio guard: if lengths differ by more than 2.5x, cannot be >= 60% similar
    if max(len_a, len_b) > 2.5 * min(len_a, len_b):
        return 0.0

    tokens_a = norm_a.split()
    tokens_b = norm_b.split()
    if not tokens_a or not tokens_b:
        return 0.0

    # Fast filter via token sets
    set_a = set(tokens_a)
    set_b = set(tokens_b)
    jaccard = compute_quick_jaccard(set_a, set_b)
    if jaccard < 0.35:
        # Cannot reach 60% SequenceMatcher if token overlap is < 35%
        return jaccard * 0.8

    # Use difflib.SequenceMatcher on tokens for word-level precision
    # Sample if very large (> 10000 tokens) to guarantee snappy performance
    if len(tokens_a) > 10000 or len(tokens_b) > 10000:
        step_a = max(1, len(tokens_a) // 10000)
        step_b = max(1, len(tokens_b) // 10000)
        tokens_a = tokens_a[::step_a]
        tokens_b = tokens_b[::step_b]

    matcher = difflib.SequenceMatcher(None, tokens_a, tokens_b, autojunk=False)
    return matcher.ratio()


def classify_tier(ratio: float) -> SimilarityTier:
    if ratio >= 0.9999:
        return SimilarityTier.EXACT
    elif ratio >= 0.85:
        return SimilarityTier.HIGHLY_SIMILAR
    elif ratio >= 0.60:
        return SimilarityTier.RELATED
    else:
        return SimilarityTier.UNRELATED


class DocumentSimilarityFinder:
    """
    Scans a directory for documents and groups similar or near-duplicate documents.
    """

    @classmethod
    def find_similar_documents(
        cls,
        root_dir: str | Path,
        extensions: Optional[list[str]] = None,
        min_similarity: float = 0.60,
        progress_callback: Optional[Callable[[str], None]] = None,
        cancel_event: Optional[threading.Event] = None,
    ) -> list[SimilarDocumentPair]:
        root = Path(root_dir).resolve()
        if not root.is_dir():
            raise ValueError(f"Invalid directory: {root}")

        ext_filter = set(ext.lower() if ext.startswith(".") else f".{ext.lower()}" for ext in (extensions or [".pdf", ".docx", ".txt", ".md"]))

        # Step 1: Collect document files
        if progress_callback:
            progress_callback("Scanning directory for eligible documents...")

        candidate_files: list[Path] = []
        for dirpath, dirnames, filenames in os.walk(str(root)):
            if cancel_event and cancel_event.is_set():
                return []
            # Skip hidden, system, and junctions
            pruned = []
            for d in dirnames:
                dp = Path(dirpath) / d
                if d.startswith(".") or d in ("$RECYCLE.BIN", "__pycache__"):
                    continue
                if is_symlink_or_junction(dp):
                    continue
                pruned.append(d)
            dirnames[:] = pruned

            for fname in filenames:
                if fname.startswith("."):
                    continue
                p = Path(dirpath) / fname
                if is_symlink_or_junction(p):
                    continue
                if p.suffix.lower() in ext_filter:
                    candidate_files.append(p)

        if len(candidate_files) < 2:
            return []

        # Step 2: Extract and normalize text
        if progress_callback:
            progress_callback(f"Extracting text from {len(candidate_files)} documents...")

        extracted: list[tuple[Path, DocumentContent, str]] = []
        for idx, file_path in enumerate(candidate_files):
            if cancel_event and cancel_event.is_set():
                return []
            if progress_callback and idx % 5 == 0:
                progress_callback(f"Extracting text ({idx + 1}/{len(candidate_files)}): {file_path.name}...")
            content = DocumentExtractor.extract(file_path)
            if content.is_valid:
                norm = normalize_text_for_comparison(content.text)
                if norm:
                    extracted.append((file_path, content, norm))

        if len(extracted) < 2:
            return []

        # Step 3: Compare pairs
        if progress_callback:
            progress_callback(f"Comparing {len(extracted)} documents for similarity...")

        pairs: list[SimilarDocumentPair] = []
        total_comps = (len(extracted) * (len(extracted) - 1)) // 2
        comp_count = 0

        for i in range(len(extracted)):
            if cancel_event and cancel_event.is_set():
                return []
            path_a, doc_a, norm_a = extracted[i]

            for j in range(i + 1, len(extracted)):
                comp_count += 1
                if cancel_event and cancel_event.is_set():
                    return []

                path_b, doc_b, norm_b = extracted[j]

                # Fast length pre-filter
                len_a = len(norm_a)
                len_b = len(norm_b)
                if max(len_a, len_b) > 3.0 * min(len_a, len_b):
                    continue

                ratio = calculate_similarity(norm_a, norm_b)
                if ratio >= min_similarity:
                    tier = classify_tier(ratio)
                    char_diff = abs(doc_a.char_count - doc_b.char_count)
                    summary = f"Similarity: {round(ratio * 100, 1)}% ({tier.value}), Size diff: {char_diff} chars"
                    pairs.append(
                        SimilarDocumentPair(
                            doc_a=path_a,
                            doc_b=path_b,
                            similarity_ratio=ratio,
                            tier=tier,
                            diff_summary=summary,
                            char_count_diff=char_diff,
                            format_a=doc_a.format,
                            format_b=doc_b.format,
                        )
                    )

        # Sort pairs by similarity descending
        pairs.sort(key=lambda p: p.similarity_ratio, reverse=True)
        return pairs
