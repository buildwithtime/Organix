"""
Organix Document Intelligence and Compare Module.
Provides document extraction, deterministic similarity scoring, and side-by-side comparison.
"""

from organix.modules.documents.extractor import DocumentContent, DocumentExtractor
from organix.modules.documents.similarity import (
    DocumentSimilarityFinder,
    SimilarDocumentPair,
    SimilarityGroup,
    SimilarityTier,
)
from organix.modules.documents.compare import (
    ComparisonSummary,
    DiffLine,
    DiffType,
    DocumentComparer,
)

__all__ = [
    "DocumentContent",
    "DocumentExtractor",
    "DocumentSimilarityFinder",
    "SimilarDocumentPair",
    "SimilarityGroup",
    "SimilarityTier",
    "ComparisonSummary",
    "DiffLine",
    "DiffType",
    "DocumentComparer",
]
