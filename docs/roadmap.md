# Organix Phased Implementation Roadmap

This roadmap organizes the development of the 10 planned modules into structured, safe, test-driven phases.

---

## Phase Breakdown

### Phase 0: Project Foundation (Current Initial Deliverable)
- [x] Inspect and document legacy `original/file_organizer_v2_2.py`.
- [x] Establish Git repository and configure `.gitignore`.
- [x] Define layered system architecture and modular directory layout.
- [x] Extract legacy parsing and sanitization logic into testable domain modules.
- [x] Implement initial unit test suite (100% testable via standard `unittest` / `pytest`).
- [x] Publish foundational project documentation and developer guide.

---

### Phase 1: Core Engine & Legacy Parity (Smart File Organizer)
**Objective**: Deliver full functional parity with `file_organizer_v2_2.py` inside the new modular architecture, while upgrading safety and testability.
- **Components**:
  - `organix.core.safety`: Path validator, Windows illegal char sanitizer, DOS reserved name filter, collision resolution.
  - `organix.core.scanner`: Directory scanner with extension filters and depth control.
  - `organix.core.file_ops`: Safe move executor with dry-run planning.
  - `organix.modules.organizer`: Creator parser, grouping rules, configurable threshold, and service layer.
  - `organix.ui`: Modernized Organizer panel with two-step workflow (Analyze -> Confirm & Move).
- **Deliverables & Verification**:
  - Unit tests for all parser rules, surname heuristics, and edge cases.
  - Integration tests for end-to-end plan generation and file movement.
  - Tkinter GUI verifying identical user workflow with smoother UI and better error reporting.

---

### Phase 2: Transaction History & Undo Engine
**Objective**: Ensure every destructive or mutating operation is recorded and reversable.
- **Components**:
  - `organix.core.history`: Transaction ledger (SQLite/JSONL persistence).
  - `organix.core.undo`: Undo service capable of safely reversing completed batches in reverse order.
  - `organix.ui.history_view`: Operation History viewer with "Undo Batch" capability.
- **Deliverables & Verification**:
  - Unit test for batch undo (moves, renames).
  - Conflict detection during undo (e.g. if target was moved or locked externally).

---

### Phase 3: Storage Scanner & File Intelligence Dashboard
**Objective**: Give users visibility into their disk usage, file types, and space hogs.
- **Components**:
  - `organix.modules.scanner`: Multi-threaded background scanner with depth and exclusion filters.
  - `organix.modules.dashboard`: Statistical aggregations (size by extension, largest files, age distribution, directory depth).
  - `organix.ui.dashboard_view`: Interactive visual summary with breakdown tables.
- **Deliverables & Verification**:
  - Performance benchmarks on directories with 10,000+ files.
  - Safety checks ensuring symlink cycles and system junctions are never traversed.

---

### Phase 4: Bulk Renaming Studio
**Objective**: Advanced, safe multi-file renaming tool with real-time preview.
- **Components**:
  - `organix.modules.renamer`: Rule engine (Find & Replace, Prefix/Suffix, Regex, Numbering sequences, Date stamps, Case transformation).
  - Collision pre-detection in preview.
  - Undo integration.
- **Deliverables & Verification**:
  - Unit tests covering all rename transformations, sequence collisions, and edge cases.

---

### Phase 5: Duplicate Finder
**Objective**: Identify redundant files with zero risk of accidental data loss.
- **Components**:
  - `organix.modules.duplicates`: Multi-stage duplicate detection (Stage 1: File size grouping; Stage 2: Quick partial hash of header/footer; Stage 3: Full SHA-256 hash).
  - Selection assistant: "Keep newest", "Keep oldest", "Keep shortest path".
  - Safe deletion: Move to Recycle Bin via Windows shell API (`send2trash` or ctypes) rather than permanent unlink.
- **Deliverables & Verification**:
  - Test suite with identical content, zero-byte files, and different-name duplicates.

---

### Phase 6: Intelligent Cleanup Assistant & Folder Comparison
**Objective**: Help users reclaim storage and compare two folder structures.
- **Components**:
  - `organix.modules.cleanup`: Stale temporary files, empty directories, broken shortcuts.
  - `organix.modules.compare`: Fast folder diff (missing files, modified files, identical files).
- **Deliverables & Verification**:
  - Dry-run verification; explicit user opt-in before touching empty or temp directories.

---

### Phase 7: Settings, Preferences & Windows Packaging
**Objective**: Finalize configuration persistence and produce standalone Windows executable.
- **Components**:
  - `organix.core.settings`: Local JSON settings (custom surname endings, default thresholds, theme preferences).
  - PyInstaller configuration (`organix.spec`) for single-EXE or directory distribution.
  - GitHub Actions CI workflow for automated testing and release builds.
