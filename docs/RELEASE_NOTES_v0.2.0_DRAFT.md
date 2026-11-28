# Organix v0.2.0 — Milestone Release Notes (Draft)
## Document Intelligence & Side-by-Side Comparison

**Milestone Version**: v0.2.0  
**Target Platform**: Windows 10 / Windows 11 (64-bit)  
**Distribution**: Standalone Portable One-Folder Application (`Organix.exe`)  
**Offline-First**: 100% local processing; zero cloud calls, zero telemetry, zero model API dependencies.

---

## 1. Overview

Organix v0.2.0 introduces **Document Intelligence & Side-by-Side Comparison**, expanding Organix from filesystem-level operations into content-aware document analysis.

This release brings:
1. **Strengthened Exact Duplicate Detection** with background cancellation, Windows symlink/junction skipping, inaccessible path error reporting, and explicit primary reference (`original_file`) vs duplicate copies separation.
2. **Modular Document Content Extraction** supporting PDF (`pypdf`), DOCX (`python-docx`), and plain text with multi-encoding fallbacks (UTF-8, UTF-8-SIG, CP1252, Latin-1) and memory-bounded extraction limits.
3. **Deterministic Document Similarity Scoring** with normalized token matching, Jaccard pre-filtering, and SequenceMatcher algorithms categorized into explicit similarity tiers (`Exact`, `Highly Similar [85-99%]`, `Related [60-84%]`, `Unrelated [<60%]`), with all similarity metrics clearly labeled as estimates.
4. **Dedicated Document Compare Workspace (Workspace 7, `Ctrl+7`)** providing dual-pane side-by-side synchronized diff viewing, change highlighting (`Added`, `Removed`, `Modified`), Next/Previous difference navigation (`Diff X of Y`), and "Differences Only" filtering.
5. **Seamless Duplicate Finder Integration** with a Scan Mode selector ("Exact Byte Duplicates" vs "Similar Documents") and a 1-click bridge (`🔍 Open in Document Compare`) to inspect and resolve similar files safely.
6. **Strict Safety Invariants**: Similar documents are guarded against accidental automated mass deletion; all deletions route through the Windows Recycle Bin (`send2trash`) and are recorded in the SQLite WAL transaction ledger for complete Undo support.

---

## 2. Integrated Workspaces (10 Workspaces)

Organix now features 10 integrated workspaces accessible via sidebar navigation or global hotkeys (`Ctrl+1` through `Ctrl+0`):

1. **📊 Storage Scanner & Dashboard (`Ctrl+1`)**: Fast Win32 scandir diagnostics, visual category canvas, Top-50 largest files.
2. **📁 Smart File Organizer (`Ctrl+2`)**: Creator handle extraction, date markers, 38+ surname heuristics, non-destructive organization.
3. **✏️ Bulk Rename Studio (`Ctrl+3`)**: Multi-rule regex, casing, sequence numbering, collision preview, atomic rollback.
4. **🧹 Intelligent Cleanup & Duplicates (`Ctrl+4`)**: 3-stage exact byte duplicate hashing + similar document detection mode with safety guardrails.
5. **🔍 Multi-Attribute File Search (`Ctrl+5`)**: Multi-dimensional attribute discovery (names, regex, sizes, dates, extensions).
6. **⚖️ Folder Comparison & Sync (`Ctrl+6`)**: Recursive directory diffing and safe differential sync.
7. **📑 Document Intelligence & Compare (`Ctrl+7`)**: **[NEW in v0.2.0]** Side-by-side document diffing for PDF, DOCX, and TXT with synchronized line navigation.
8. **🕒 Folder Monitoring & Automation (`Ctrl+8`)**: Background directory watcher and automatic organization triggers.
9. **📜 History, Undo & Quarantine (`Ctrl+9`)**: ACID-logged SQLite transaction ledger with 1-click batch undo.
10. **⚙️ Preferences & Settings (`Ctrl+0`)**: Configuration parameters, default directories, safety thresholds.

---

## 3. Core Technical Specifications

### Document Extraction Architecture (`organix.modules.documents.extractor`)
- **PDF Extraction**: Extracted page-by-page using pure Python `pypdf`. Detects encryption / password protection gracefully. Emits informative warnings for image-only or scanned documents without extractable text.
- **DOCX Extraction**: Extracted using `python-docx`. Collects paragraphs, nested table cells, and document core properties (Title, Author, Created date).
- **Text Extraction**: Multi-encoding decoder trying `utf-8`, `utf-8-sig`, `cp1252`, `latin-1` with fallback replacement.
- **Memory Guardrails**: Hard limit capped at `MAX_EXTRACT_CHARS = 5,000,000` to prevent out-of-memory states on giant files.

### Deterministic Similarity Engine (`organix.modules.documents.similarity`)
- **Normalization**: Unicode whitespace collapse, newline standardization, case folding, and punctuation normalization.
- **Fast Jaccard Pre-filter**: Eliminates documents with <35% token vocabulary overlap before executing expensive sequence matching.
- **Tier Classification**:
  - `Exact` (100% text match)
  - `Highly Similar` (85.0% – 99.9%)
  - `Related` (60.0% – 84.9%)
  - `Unrelated` (< 60.0%)
- **Explicit Labeling**: All calculated similarity percentages are displayed as estimates (`e.g. 91.2% (Estimate)`) to reinforce user review.

### Side-by-Side Diff Engine (`organix.modules.documents.compare`)
- **Aligned Diff Lines**: Generates matched line pairs (`DiffLine`) with line numbers for Document A and Document B.
- **Visual Styling**:
  - `Added`: Soft Green (`#DCFCE7` / `#166534`)
  - `Removed`: Soft Red (`#FEE2E2` / `#991B1B`)
  - `Modified`: Soft Yellow (`#FEF3C7` / `#92400E`)
  - `Empty / Gap`: Soft Slate (`#F1F5F9`)
- **Synchronized Navigation**: Double text editors with linked vertical scrolling, `▲ Prev Diff` / `▼ Next Diff` buttons, and position tracking (`Difference X of Y`).
- **View Filter**: Instant toggle between "Show All Lines" and "Differences Only".

---

## 4. Test & Verification Summary

- **Total Test Suite**: 78 automated tests (all passing).
- **New Test Suite**: `tests/test_document_intelligence.py` (15 focused tests covering extraction, similarity tiers, diff alignment, cancellation, symlinks, and safety invariants).
- **Standalone Package**: Built and verified with PyInstaller 6.22.3 on Windows x64.
- **Process Verification**: Verified via `tests/verify_standalone.py` with 0 DLL errors, main UI rendered, and clean exit code 0 on `WM_CLOSE`.
