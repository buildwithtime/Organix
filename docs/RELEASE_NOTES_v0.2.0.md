# Organix v0.2.0 — Release Notes & Technical Specification
## Document Intelligence & Side-by-Side Comparison

**Release Candidate**: v0.2.0-RC1  
**Target Platform**: Windows 10 / Windows 11 (64-bit)  
**Distribution**: Standalone Portable One-Folder Application (`Organix_v0.2.0_RC1_Windows_x64.zip`)  
**Offline-First**: 100% local processing; zero cloud calls, zero telemetry, zero model API dependencies.

---

## 1. Overview

Organix v0.2.0 introduces **Document Intelligence & Side-by-Side Comparison**, expanding Organix from filesystem-level operations into content-aware document analysis.

---

## 2. New Features

### 📑 Document Compare Workspace (Workspace 7, `Ctrl+7`)
- Dedicated dual-pane side-by-side synchronized diff viewer for PDF, DOCX, and TXT files.
- Visual line difference styling:
  - `Added`: Soft Green (`#DCFCE7` / `#166534`)
  - `Removed`: Soft Red (`#FEE2E2` / `#991B1B`)
  - `Modified`: Soft Yellow (`#FEF3C7` / `#92400E`)
  - `Empty / Gap`: Soft Slate (`#F1F5F9`)
- Integrated difference navigation toolbar:
  - `▲ Prev Diff` / `▼ Next Diff` controls with live position indicator (`Difference X of Y`).
  - View filter toggle: "Show All Lines" vs "Differences Only".
  - One-click `⇄ Swap A & B` with automatic diff recalculation and inverted diff metrics.

### 📄 Offline Document Content Extraction
- Pure Python PDF text extraction via `pypdf`, page count inspection, and non-fatal page error isolation.
- Word document extraction via `python-docx` for paragraphs, tables, and document metadata (Title, Author, Created date).
- Multi-encoding plain text extraction (`utf-8`, `utf-8-sig`, `cp1252`, `latin-1`, `replace`).
- Memory guardrails: `MAX_EXTRACT_CHARS = 5,000,000` to prevent out-of-memory errors on massive documents.

### 🔍 Deterministic Document Similarity Scoring
- Deterministic text normalization: case folding, whitespace collapsing, and punctuation normalization.
- Fast Jaccard vocabulary pre-filter eliminating documents with $<35\%$ token overlap.
- Tiered classification:
  - `Exact` (100% text identity)
  - `Highly Similar` (85.0% – 99.9%)
  - `Related` (60.0% – 84.9%)
  - `Unrelated` ($<60.0\%$)
- Formatted percentages clearly indicate estimates (e.g. `74.0% (Estimate)`), reserving `100% (Identical Text)` for exact matches.

### 🧹 Similar Documents Integration in Duplicate Finder
- Scan Mode selector in Duplicate Finder: "Exact Byte Duplicates" vs "Similar Documents (.pdf, .docx, .txt)".
- One-click bridge button (`🔍 Open in Document Compare`) and double-click row activation to inspect similar files in Workspace 7.

---

## 3. Improvements & Architectural Refinements

- **Consistent Similarity Scoring**: Unified `DocumentComparer` and `DocumentSimilarityFinder` on the normalized token similarity algorithm, ensuring identical similarity figures across workspaces.
- **Enhanced Duplicate Detection**: Background cancellation (`threading.Event`), automatic skipping of Windows symlinks and NTFS directory junctions, and tracking of inaccessible files.
- **Resilient Extraction**: Empty 0-byte files, corrupted headers, and scanned image-only PDFs emit clear warnings without crashing the runtime.
- **Graceful UI Responsiveness**: All extraction, hashing, and comparison workloads execute on background threads (`AsyncWorker`) with chunked Treeview rendering.

---

## 4. Safety Invariants

- **Accidental Mass Deletion Prevention**: Mass deletion is strictly disabled in Similar Documents mode. Attempting to recycle similar files triggers a safety dialog and aborts.
- **Zero-Overwrite File Operations**: Auto-numbering collision resolution (`file_1.ext`).
- **Recycle Bin Routing**: All deletions route through the Windows Recycle Bin via `send2trash`.
- **Persistent Audit Logging**: Operations recorded in ACID-compliant SQLite WAL ledger with 1-click batch undo.

---

## 5. Validation Summary

- **Automated Regression Suite**: 85 / 85 tests passing.
- **PDF Intelligence Validation**: Verified against user-supplied real-world PDFs (`sample-pdf-a4-size-65kb.pdf`, `basic-text.pdf`) and controlled test fixtures (`Organix_Test_Document_A.pdf`, `Organix_Test_Document_B.pdf`).
- **Standalone Packaging**: Tested via `verify_standalone.py` on clean Windows x64 environment with zero DLL errors and clean process termination.
