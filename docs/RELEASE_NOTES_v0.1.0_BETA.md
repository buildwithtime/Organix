# Organix v0.1.0-beta — Release Notes & Technical Specification

**Release Version**: v0.1.0-beta  
**Platform**: Windows 10 / Windows 11 (64-bit)  
**Distribution**: Standalone Portable One-Folder Application (`Organix_v0.1.0_Windows_x64.zip`)  
**Offline-First**: 100% local execution; zero telemetry, zero accounts, zero cloud dependencies.

---

## 1. About Organix

Organix is a modular desktop file management platform designed for high-performance, non-destructive disk operations on Windows. It combines non-blocking storage diagnostics, creator-based file organization, collision-safe bulk renaming, duplicate detection, deep file search, folder comparison, background automation profiles, and an ACID-logged undo engine.

---

## 2. Integrated Workspaces

Organix features 9 integrated workspaces accessible via mouse or global hotkeys (`Ctrl+1` through `Ctrl+9`):

### 1. 📊 Storage Scanner & Intelligence Dashboard (`Ctrl+1`)
- High-speed directory scanner powered by `os.scandir` (Win32 `FindFirstFileW` in C; 5,000–30,000 files/sec).
- Real-time proportional multi-category visual storage canvas.
- Automatic file taxonomy mapping (Images, Videos, Audio, Documents, Archives, Code & Data, Executables, System/Temp).
- Memory-bounded Top-50 largest file detection using streaming min-heaps (`heapq`).
- Non-blocking background worker with live cancellation and symlink/junction cycle prevention.

### 2. 📁 Smart File Organizer (`Ctrl+2`)
- Proven creator-based file organization engine with 100% feature parity to reference implementation (`file_organizer_v2_2.py`).
- Creator handle extraction via date markers (`_YYYY-MM-DD_`) and 10-digit timestamp IDs.
- Common surname heuristic splitting for 38+ recognized surname patterns.
- Threshold grouping filter and extension filters.
- Guaranteed collision resolution: auto-numbers conflicting destination files (`file_1.ext`) to ensure zero overwriting.
- Two-step execution: Dry-Run Inspection $\rightarrow$ User Confirmation $\rightarrow$ Atomic Movement.

### 3. ✏️ Bulk Rename Studio (`Ctrl+3`)
- Multi-rule transformations:
  - Find & Replace (plain text and regex)
  - Prefix & Suffix addition
  - Letter Casing (`Title Case`, `lowercase`, `UPPERCASE`, `camelCase`)
  - Sequence Numbering (`start`, `padding`, prefix)
  - Date Stamping
- Pre-execution collision detection: blocks execution if internal batch duplicates or disk filename conflicts exist.
- Windows NTFS case-only rename support (`file.txt` $\rightarrow$ `FILE.txt`) via intermediate bridge files (`.org_tmp_...`).
- Automatic safety rollback: if an operation fails midway, all changes in that batch are instantly reverted.

### 4. 🧹 Intelligent Cleanup Assistant & Duplicate Finder (`Ctrl+4`)
- **3-Stage Fast Duplicate Detection**:
  - Stage 1: Group by byte size.
  - Stage 2: Prefix hash verification using 4KB partial MD5.
  - Stage 3: Byte-exact verification using full SHA-256 for genuine collision resistance.
- Zero-byte empty file detection and temporary file cleaner (`.tmp`, `.log`, `.bak`, `.old`, `~*`).
- Non-destructive deletion through the native Windows Recycle Bin (`send2trash`).

### 5. 🔍 Multi-Attribute File Search & Query (`Ctrl+5`)
- Filter across four dimensions simultaneously:
  - Filename / Regex pattern
  - Extension set (e.g. `.pdf,.docx,.xlsx`)
  - File size bounds (minimum and maximum in KB/MB/GB)
  - Modification date boundaries (start date and end date)
- Instant result table with path, formatted size, and modification timestamp.

### 6. ⚖️ Folder Comparison & Differential Sync (`Ctrl+6`)
- Side-by-side recursive folder diffing:
  - Files only in Source
  - Files only in Target
  - Files in Both with matching sizes & timestamps
  - Files in Both with different sizes or modification times
- Non-destructive differential sync with dry-run preview and automatic collision resolution.

### 7. 🕒 Background Folder Monitoring & Automation Profiles (`Ctrl+7`)
- Non-blocking folder monitoring powered by background daemon thread.
- Automation profiles with user-defined pattern matching rules.
- Real-time event log tracking detected, organized, and skipped files.
- Thread-safe pause, resume, and graceful app-exit shutdown.

### 8. 📜 Operation History, Undo & Quarantine Vault (`Ctrl+8`)
- SQLite transaction ledger (WAL journal mode) persistently recording every file mutation.
- One-click reversible batch undo in reverse chronological order (LIFO).
- Quarantine Vault: isolates files with SHA-256 integrity records, permitting 100% byte-accurate restoration or safe removal to the Recycle Bin.

### 9. ⚙️ Settings & Application Preferences (`Ctrl+9`)
- Persistent configuration stored in `%LOCALAPPDATA%\Organix\settings.json`.
- Platform UI theme selector (`vista`, `clam`, `winnative`, `default`).
- Default scan thresholds, safety confirmation toggles, and Recycle Bin preferences.

---

## 3. Verified Safety Invariants

- **Never Overwrite**: Conflicting destination paths automatically append `_1`, `_2`, etc.
- **No Permanent Deletion**: File removal is routed through the native Windows Recycle Bin.
- **Startup File Safety**: Launching Organix performs zero disk mutations; user folders remain strictly untouched.
- **Symlink Protection**: Loop detection stops infinite junction traversal on Windows NTFS.
- **Rollback Guarantee**: Failed multi-file batches automatically restore moved files.

---

## 4. Third-Party Dependencies & Licenses

| Component | Version | License | Commercial / Public Safe? |
| :--- | :--- | :--- | :--- |
| **Python Standard Library** | 3.11.9 | PSF License | Yes |
| **send2trash** | 2.2.0 | BSD 3-Clause | Yes |
| **openpyxl** | 3.1.5 | MIT License | Yes |
| **PyInstaller (Build Tool)** | 6.12.0 | GPLv2 with Special Exception | Yes |

---

## 5. Build & Packaging Verification

- Built with PyInstaller 6.22.3 standalone spec: `pyinstaller --clean --noconfirm organix.spec`
- Packaged as portable ZIP: `dist/Organix_v0.1.0_Windows_x64.zip`
- Package Size: `22,394,030 bytes` (~22.4 MB)
- Package SHA-256 Checksum: `0D995B4E4E01990EF600F33F272A0E023F436B27F88D8700DDCED8F095632ECA`
- Interface Architecture: Modern Windows productivity shell with fixed left navigation sidebar, KPI metric cards, and responsive surface styling.
- Concurrency Architecture: 100% non-blocking background workers (`AsyncWorker`), thread-safe queues, throttled progress updates, and chunked table insertions.
- Runtime Verified: Standalone launch of `Organix.exe` and standalone extracted ZIP confirmed (window initialized, zero DLL errors, clean WM_CLOSE exit code 0).
- All 63 automated tests passing + large-directory stress tests.
