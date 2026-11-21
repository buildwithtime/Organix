# Legacy Implementation Audit & Refactoring Analysis

## 1. Reference Artifact Overview
- **Source File**: `original/file_organizer_v2_2.py`
- **Application Title**: `File Organizer V2.2`
- **Lines of Code**: 365 LOC
- **Status**: Read-only reference; preserved untouched per project governance.

---

## 2. Inventory of Existing Functionality

The legacy script is a monolithic single-file script combining Tkinter UI widgets, file parsing, directory scanning, and disk mutations.

### 2.1 Parsing & Normalization Logic
1. `creator_name(filename: str) -> str`:
   - Extracts stem from filename.
   - Detects date markers with regex `r"_\d{4}-\d{2}-\d{2}(?=_|$)"` (e.g. `_2026-10-19_` or at end).
   - If not found, falls back to 10-digit ID markers `r"_\d{10}(?=_|$)"`.
   - Strips surrounding spaces, dots, and underscores.
   - Returns extracted handle or `"Unknown"`.
2. `COMMON_SURNAME_ENDINGS`:
   - Tuple of 38 common surnames (predominantly Indian: `malhotra`, `chopra`, `sharma`, `patel`, `menon`, etc.).
3. `display_creator_name(raw_name: str) -> str`:
   - Converts handles into human-readable directory and display names.
   - Handles delimiter-separated words (`_`, `.`, `-`, spaces).
   - Handles camelCase via regex `r"[A-Z]?[a-z]+|[A-Z]+(?=[A-Z][a-z]|\b)|\d+"`.
   - Heuristically detects concatenated lowercase surname suffixes from `COMMON_SURNAME_ENDINGS` (e.g., `aashritamalhotra` -> `Aashrita Malhotra`).
   - Capitalizes each word token; preserves numeric strings.
4. `safe_folder_name(name: str) -> str`:
   - Sanitizes Windows reserved characters using `r'[<>:"/\\|?*\x00-\x1f]' -> '_'`.
   - Strips trailing dots and spaces (illegal on NTFS/FAT Windows paths).
   - Defaults to `"Unknown"` if empty.

### 2.2 File System Scanning & Collision Protection
1. `unique_destination(path: Path) -> Path`:
   - Detects target file existence.
   - Incrementally appends ` (1)`, ` (2)`, etc. before the file extension until an unused path is found.
2. Direct-folder scanning:
   - Uses `folder.iterdir()` non-recursively.
   - Skips non-files and symlinks (`not path.is_file() or path.is_symlink()`).
   - Extension filter allows case-insensitive filtering by extension list (comma/semicolon separated).
   - Evaluates minimum file count threshold (default 5).

### 2.3 User Interface (Tkinter)
- Monolithic class `FileOrganizerApp(root: tk.Tk)`.
- Geometry: `1050x650`, minimum size `820x500`.
- Components:
  - Folder selection with `filedialog.askdirectory`.
  - Settings: Threshold entry, extension filter entry.
  - Action buttons: "1. Analyze / Preview" and "2. Move Files into Creator Folders".
  - Results Table: `ttk.Treeview` with 4 columns:
    - `creator`: Creator name
    - `count`: Group size
    - `filename`: File name
    - `destination`: Destination folder
  - Scrollbars: Dual vertical and horizontal scrollbars.
  - Status label showing scan metrics.
- Execution:
  - Dry-run analysis generates a `plan` list of `(source, destination, creator)`.
  - Execution asks for confirmation dialog via `messagebox.askyesno`.
  - Executes moves via `shutil.move` sequentially on the UI thread.

---

## 3. Reusable Logic vs. Refactoring Requirements

| Component | Current State in `file_organizer_v2_2.py` | Refactoring Requirement for Organix |
| :--- | :--- | :--- |
| **Parsing Logic** | Tightly coupled in module root functions | Extract into pure domain module `organix.modules.organizer.parser`. Add 100% test coverage. |
| **Surname Heuristics** | Hardcoded tuple `COMMON_SURNAME_ENDINGS` | Make configurable/extensible via user settings while retaining default presets. |
| **Path Sanitization** | `safe_folder_name` handles basic Windows chars | Promote to centralized safety utility `organix.core.safety` with comprehensive NTFS reserved name handling (`CON`, `PRN`, `AUX`, `NUL`, `COM1-9`, `LPT1-9`). |
| **Collision Resolution** | `unique_destination` loops on disk | Extract into `organix.core.safety` with strategy support (`RENAME_INCREMENTAL`, `SKIP`, `FAIL`). |
| **Scanning** | Hardcoded inside `analyze()` UI method | Refactor into `organix.core.scanner` with non-blocking generator, recursion control, filter pipelines, and progress callbacks. |
| **Execution** | Synchronous `shutil.move` in UI thread | Move to background worker with `organix.core.file_ops` and real-time progress callbacks to prevent UI freezing. |
| **Operation History** | None (only transient UI summary) | Implement persistent operation ledger (`organix.core.history`) recording transaction metadata. |
| **Undo Engine** | Missing | Enable reverse operations using the transaction ledger (`organix.core.history`). |
| **UI Structure** | Single monolithic Tkinter class | Modularize into a unified navigation shell hosting swappable module panels (Scanner, Organizer, Renamer, Duplicates, etc.). |

---

## 4. Preservation Guarantee
All core extraction algorithms from `file_organizer_v2_2.py`:
- Date marker matching `_\d{4}-\d{2}-\d{2}`
- ID marker matching `_\d{10}`
- CamelCase and surname splitting
- Windows path cleaning
- Safe non-overwriting destination calculation
are verified via dedicated unit tests in `tests/unit/test_legacy_parser.py` ensuring backward compatibility and feature parity.
