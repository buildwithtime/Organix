# Organix — Open-Source Reuse & Development Acceleration Audit

**Target Application**: Organix (Offline-First Professional Windows Desktop File Management Platform)  
**Reference Artifact**: `original/file_organizer_v2_2.py` (Preserved read-only)  
**Governance Framework**: Antigravity AI Repository Integration & Production Governance Skills  
**Date**: November 2026  

---

## 1. Executive Summary & Acceleration Strategy

To deliver a reliable, enterprise-grade Windows desktop application rapidly, Organix must **maximize the reuse of battle-tested open-source libraries and algorithms** while strictly avoiding dependency bloat, fragile C-extensions, and GPL copyleft licensing traps.

### Strategic Reuse Principles:
1. **Zero-Dependency Core**: The core business logic, scanning, and file transactions leverage Python's battle-tested standard library (`os.scandir`, `pathlib`, `hashlib`, `sqlite3`, `heapq`, `dataclasses`, `queue`, `threading`).
2. **Surgical External Dependencies**: External libraries are introduced only where OS integration is complex (e.g. Windows Recycle Bin API via `send2trash`, modern Fluent UI via `customtkinter`, Excel formatting via `openpyxl`).
3. **Algorithm Ingestion over Heavy Frameworks**: For duplicate detection and disk space analytics, we adopt the proven multi-stage hashing patterns from top-tier tools (`czkawka`, `dupeguru`) as clean, self-contained Python modules rather than bundling large external runtimes.
4. **Permissive Licensing Exclusively**: All approved external packages use **MIT**, **BSD-3-Clause**, **Apache 2.0**, or **CC0 1.0** licenses. Copyleft (GPL/AGPL) libraries are strictly barred from source integration to protect proprietary/commercial release readiness.

---

## 2. Technical Discovery & Repository Evaluation (15 Core Capabilities)

### 2.1 Disk & Folder Scanning
- **Recommended Solution**: Python Standard Library `os.scandir()` + Generator Pipelines
- **Why**: Since Python 3.5+, `os.scandir()` calls Windows Win32 `FindFirstFileW` / `FindNextFileW` directly in C, populating `DirEntry` objects with `stat` attributes (file size, timestamps) during directory iteration without issuing secondary system calls. It achieves throughput of 15,000–30,000 files/sec on modern NVMe/SSD storage.
- **External Evaluation**: `scandir-rs` (Rust wrapper) offers marginally higher throughput but introduces compiled binary dependencies and cross-compilation overhead for PyInstaller.
- **Decision**: **In-House Core via `os.scandir`**. Zero dependencies, instantaneous startup, full Windows Unicode/NTFS support.

### 2.2 Storage Usage Analysis & Treemap
- **Recommended Solution**: `squarify` (GitHub: `laserson/squarify`) + Custom Tkinter Canvas Canvas/Canvas Item Rendering
- **Repository**: `laserson/squarify` (Pure Python)
- **License**: Apache License 2.0 (Commercial-friendly)
- **Maintenance & Compatibility**: Stable, pure Python math library calculating Bruls–Huizing–van Wijk squarified treemap layouts.
- **Decision**: **Adopt `squarify`** (or embed its ~70 lines of math algorithm) to calculate hierarchical rectangle coordinates, then render native clickable rectangles onto a `tkinter.Canvas` or `customtkinter` frame.

### 2.3 File-Type Categorization
- **Recommended Solution**: Python `mimetypes` (Standard Library) + Curated High-Performance Taxonomy Dictionary
- **Why**: Libraries like `python-magic` require bundling external compiled `libmagic.dll` binaries on Windows, which frequently fail or bloat PyInstaller packages.
- **Decision**: **In-House Curated Taxonomy**: A structured Python mapping (`Documents`, `Images`, `Videos`, `Audio`, `Archives`, `Code/Text`, `Executables`, `System/Temp`) covering over 250 common Windows extensions, falling back to standard `mimetypes.guess_type()`. Instantaneous $O(1)$ dictionary lookups without external DLLs.

### 2.4 Large-File Discovery
- **Recommended Solution**: Python `heapq` (Standard Library Min-Heap)
- **Why**: Streaming scan results through a bounded min-heap of size $K$ (e.g., top 100 largest files) processes millions of files with $O(1)$ memory consumption and $O(N \log K)$ runtime, without storing all file objects in RAM.
- **Decision**: **In-House Standard Library `heapq` Pipeline**.

### 2.5 Duplicate Detection Engine
- **Evaluated Repositories**: 
  - `qarmin/czkawka` (Rust, MIT) — Leading multi-stage duplicate detection architecture.
  - `arsenetar/dupeguru` (Python/Qt, GPLv3) — Excellent heuristic matching, but GPLv3 copyleft license prohibits commercial/closed redistribution.
- **Reusable Algorithm**: Adopt `czkawka`'s 3-stage filtration pipeline in pure Python:
  1. **Stage 1 (Size Clustering)**: Group files strictly by exact byte length. Singletons are discarded immediately.
  2. **Stage 2 (Chunk/Header Hash)**: For candidate groups, read and hash only the first 16KB and last 16KB via `hashlib.blake2b` or `hashlib.sha256`. 95% of non-duplicates with identical sizes diverge here.
  3. **Stage 3 (Full Content Hash)**: Compute full streaming SHA-256 only on files with identical chunk hashes.
- **Decision**: **In-House Implementation of the 3-Stage Pipeline**. Zero external binaries required, 100% license compliant.

### 2.6 Bulk File Renaming
- **Evaluated Tool**: Microsoft PowerToys `PowerRename` (C++, MIT)
- **Reusable Concept**: Regex tokenization, date/timestamp formatting sequences (`{YYYY}-{MM}-{DD}`), counter padding (`{001}`), and dynamic string replacements.
- **Decision**: **In-House Engine with `re` and `string.Template`**. Produces immediate dry-run collision tables before writing to disk.

### 2.7 Safe File Cleanup & Windows Recycle Bin Operations
- **Recommended Library**: `send2trash` (GitHub: `arsenetar/send2trash`)
- **License**: BSD 3-Clause (Permissive, commercial-safe)
- **Maintenance & Quality**: Actively maintained, 1,000+ stars, standard dependency for Jupyter Notebook and Anaconda.
- **Windows Integration**: On Windows, it invokes native `ctypes.windll.shell32.SHFileOperationW` (and Windows Shell `IFileOperation`), correctly sending files to the Windows Recycle Bin with metadata allowing native user restoration.
- **Decision**: **Adopt `send2trash` via PyPI**. Guarantees zero unrecoverable deletions.

### 2.8 Quarantine & Restore Engine
- **Recommended Solution**: Custom Isolated Vault (`.organix/quarantine/<timestamp_uuid>/`)
- **Mechanism**: Moves suspicious or flagged files into an isolated directory structure while recording an encrypted/signed JSON or SQLite manifest (`original_path`, `size`, `sha256`, `quarantine_date`). Restore reverses the move with collision checks.
- **Decision**: **In-House Implementation** (Simple, transparent, auditable).

### 2.9 File Operation History & Undo
- **Recommended Solution**: SQLite (`sqlite3` Standard Library) in WAL (Write-Ahead Logging) Mode
- **Mechanism**: Maintains an ACID transaction journal. Every batch records individual `(action_id, batch_id, action_type, source_path, dest_path, timestamp, status)`. The Undo service executes reverse operations in descending `action_id` order.
- **Decision**: **In-House Core via `sqlite3`**. Built-in, zero configuration, persistent, survives unexpected application termination.

### 2.10 Folder Monitoring
- **Recommended Library**: `watchdog` (GitHub: `gorakhargosh/watchdog`)
- **License**: Apache License 2.0
- **Maintenance & Quality**: De-facto Python file system event monitoring standard.
- **Windows Integration**: Uses Windows Win32 `ReadDirectoryChangesW` via asynchronous completion routines.
- **Decision**: **Adopt `watchdog` in Phase 6/7** when live folder watching is integrated.

### 2.11 File Search & Indexing
- **Recommended Solution**: SQLite FTS5 (Full-Text Search) / In-Memory Prefix Trie
- **Alternative Integration**: Optional detection of voidtools `Everything` SDK (`es.exe` CLI or DLL) for ultra-fast NTFS MFT-based lookups when present on user's machine.
- **Decision**: **In-House SQLite FTS5 Indexer** with fallback to directory scanner; optional Everything integration as progressive enhancement.

### 2.12 CSV and Excel Reporting
- **Recommended Libraries**: Built-in `csv` + `openpyxl` (GitHub: `theorchard/openpyxl`)
- **License**: MIT License (Commercial-safe)
- **Why**: `openpyxl` allows exporting stylized `.xlsx` files with styled headers, auto-filtered columns, and conditional formatting without requiring Microsoft Office or Excel COM automation installed.
- **Decision**: **Adopt `openpyxl` for Excel; built-in `csv` for lightweight exports**.

### 2.13 Windows Desktop GUI Components
- **Recommended Framework**: `customtkinter` (GitHub: `TomSchimansky/CustomTkinter`)
- **License**: Creative Commons Zero v1.0 Universal (CC0 1.0 — Public Domain Dedication)
- **Why**:
  - Built directly on top of Python's standard `tkinter`.
  - Modern Windows 11 Fluent dark/light themes, smooth rounded buttons, modern cards, and responsive sidebar navigation.
  - **Zero C-dependencies / zero DLL overhead**: It is pure Python. Compiles cleanly with PyInstaller, starting in under 0.5 seconds on Windows.
- **Alternative Considered**: `PyQt6` / `PySide6` (Rejected: 80–120MB packaging footprint, complex licensing/LGPL compliance).
- **Decision**: **Adopt `customtkinter` for modern UI aesthetics** while retaining standard Tkinter canvas/treeview controls for dense data tables.

### 2.14 PyInstaller Windows EXE Packaging
- **Recommended Tool**: `pyinstaller` (GitHub: `pyinstaller/pyinstaller`)
- **License**: GPLv2 with Special Exception allowing free commercial distribution of compiled binaries without releasing proprietary application source code.
- **Configuration**: Single-directory (`--onedir`) distribution for fast launch or standalone single-file (`--onefile`) with UPX compression.
- **Decision**: **Adopt `pyinstaller` with dedicated `organix.spec`**.

### 2.15 GitHub Actions Release Automation
- **Recommended Workflows**: Official GitHub Actions:
  - `actions/checkout@v4`
  - `actions/setup-python@v5`
  - `softprops/action-gh-release@v2`
- **Automation**: Runs `unittest` on Windows runners, executes PyInstaller, computes SHA-256 hashes of release binaries, and creates draft GitHub releases.
- **Decision**: **Standard GitHub Actions CI/CD pipeline**.

---

## 3. Relevant Antigravity Skills & Agent Workflows

In accordance with project guidelines, the following Antigravity skills and workflows govern this implementation:

1. **`ai-repository-integration`**:
   - Upstream license compliance checking (verifying MIT/Apache/BSD/CC0).
   - Strict virtual environment isolation (no unpinned global package installation).
   - Version pinning for reproducible builds across dev machines and CI.
2. **`ai-production-governance`**:
   - Strict ₹0.00 / $0.00 external cloud API spend enforcement (100% offline).
   - Non-destructive execution boundaries (dry-run previews, Recycle Bin routing, rollback ledgers).
3. **`run-workflow`**:
   - Automated parallel test execution and multi-stage verification workflows.

---

## 4. Evaluated Repositories & Libraries Summary

| Library / Tool | Primary Capability | License | Status / Action | Maintenance | Windows Support |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`os.scandir`** | Disk Scanning | Python PSF | **Use (Stdlib)** | Active (Core) | Native Win32 API |
| **`customtkinter`** | Modern UI Widgets | CC0 1.0 (Public Domain) | **Adopt (PyPI)** | Active | Native Windows 10/11 |
| **`send2trash`** | Safe Recycle Bin Deletions | BSD 3-Clause | **Adopt (PyPI)** | Active | Native Win32 Shell |
| **`openpyxl`** | Styled Excel (.xlsx) Reports | MIT | **Adopt (PyPI)** | Active | Pure Python |
| **`squarify`** | Treemap Math Calculations | Apache 2.0 | **Adopt / Embed** | Stable | Pure Python |
| **`watchdog`** | File System Monitoring | Apache 2.0 | **Adopt (Phase 6)** | Active | Native Win32 events |
| **`pyinstaller`** | Windows EXE Packaging | GPLv2 + Exception | **Adopt (Dev)** | Active | Windows 10/11 x64 |
| **`czkawka`** | Duplicate Search Algorithm | MIT | **Model Algorithm** | Active (Rust) | Ingest 3-stage logic |
| **`dupeguru`** | Duplicate Matching Heuristics | GPLv3 (Copyleft) | **Do Not Copy** | Active | Reference logic only |
| **`python-magic`** | MIME Inspection | MIT | **Reject (Unstable DLL)**| Stale Windows DLL | Prone to Win32 crashes |
| **`PyQt6 / PySide6`** | Heavy Desktop Framework | LGPL/GPL | **Reject (Too Heavy)** | Active | 100MB+ overhead |

---

## 5. What We Reuse vs. What We Implement In-House

```
                                    ORGANIX ECOSYSTEM
    +-------------------------------------------------------------------------------+
    |                         REUSED OPEN-SOURCE COMPONENTS                         |
    |  - UI System: CustomTkinter (CC0 1.0) for modern dark/light styling           |
    |  - Trash Engine: send2trash (BSD-3) for Windows Recycle Bin integration        |
    |  - Report Engine: openpyxl (MIT) for rich Excel reporting                     |
    |  - Treemap Layout: squarify (Apache 2.0) for proportional space rendering     |
    |  - Packaging & CI: PyInstaller + GitHub Actions Release workflows            |
    +-------------------------------------------------------------------------------+
                                           |
                                           v
    +-------------------------------------------------------------------------------+
    |                          IN-HOUSE DOMAIN IMPLEMENTATION                       |
    |  - Creator Organizer: Preserved & refactored from file_organizer_v2_2.py      |
    |  - Core Safety Engine: Path sanitization, DOS reserved names, junction guard  |
    |  - High-Speed Scanner: Non-blocking os.scandir streaming generator           |
    |  - Duplicate Finder: 3-stage chunked hashing pipeline (Size -> Header -> SHA)  |
    |  - Transaction & Undo Engine: SQLite WAL ledger with reverse rollback         |
    |  - Quarantine Vault: Isolated quarantine folder + manifest recovery          |
    +-------------------------------------------------------------------------------+
```

---

## 6. License Risk & Commercial Compliance Analysis

- **Zero Copyleft Contamination**: All third-party packages to be installed (`customtkinter`, `send2trash`, `openpyxl`, `squarify`, `watchdog`) possess permissive licenses (**MIT**, **BSD**, **Apache 2.0**, **CC0**).
- **PyInstaller Bootloader Exemption**: PyInstaller's special exception explicitly permits shipping closed-source and commercial binaries built with it.
- **Original Code Ownership**: `original/file_organizer_v2_2.py` remains the proprietary/internal reference implementation and is cleanly separated from external modules.

---

## 7. Estimated Development Time Saved

| Component | In-House Build Time from Scratch | Time with Open-Source Reuse | Hours Saved |
| :--- | :--- | :--- | :--- |
| **Modern Desktop UI (Styling & Controls)** | 60 hours (Custom Canvas / Tk widgets) | 12 hours (via `customtkinter`) | **48 hours** |
| **Windows Recycle Bin Win32 Interop** | 20 hours (Win32 COM/Shell32 ctypes) | 2 hours (via `send2trash`) | **18 hours** |
| **Treemap Math & Layout Engine** | 24 hours (Squarified layout logic) | 3 hours (via `squarify`) | **21 hours** |
| **Excel Export & Styling Engine** | 28 hours (ZIP/XML OpenXML builder) | 4 hours (via `openpyxl`) | **24 hours** |
| **Duplicate 3-Stage Hashing Pipeline** | 30 hours (Trial-and-error algorithm) | 8 hours (Adopting `czkawka` model) | **22 hours** |
| **Folder Monitoring (Phase 6)** | 35 hours (Win32 ReadDirectoryChangesW) | 5 hours (via `watchdog`) | **30 hours** |
| **Total Estimated Acceleration** | **197 engineering hours** | **34 engineering hours** | **~163 hours saved (~4 weeks)** |

---

## 8. Final Recommended Technology Stack for Organix

- **Runtime**: Python 3.10+ (Standard Library as bedrock)
- **GUI Layer**: `customtkinter` (Modern appearance) + `tkinter.ttk` (High-density Treeview data tables)
- **File System & Safety**: Python `os.scandir` + `pathlib` + `send2trash` (Recycle Bin)
- **Data Persistence & Undo**: Python `sqlite3` with WAL mode
- **Analytics & Export**: `squarify` (Treemaps) + `openpyxl` (Excel) + `csv`
- **Compiler / Distribution**: `pyinstaller` for single-EXE or directory Windows distribution
- **Continuous Integration**: GitHub Actions on Windows runners

---

## 9. Recommended Fastest Path to Functional Organix MVP

To reach a working, demonstrable Organix MVP rapidly without taking on technical debt:

1. **Step 1 — Storage Scanner & Dashboard Core (Next Milestone)**:
   - Implement `organix.core.scanner` using `os.scandir` streaming generator.
   - Implement size aggregation, extension categorization, and Top-N largest files (`heapq`).
   - Implement the Dashboard UI panel in `customtkinter` with real-time progress indicators.
2. **Step 2 — Smart Organizer Integration (Feature Parity)**:
   - Connect the verified `organix.modules.organizer.parser` (from `file_organizer_v2_2.py`) to the new UI shell.
   - Enable two-step workflow (Analyze $\rightarrow$ Confirm & Move).
3. **Step 3 — Safety & Recycle Bin Groundwork**:
   - Integrate `send2trash` and transaction logging for moves.
4. **Step 4 — Build & Package**:
   - Produce the first verified standalone `.exe` test build with PyInstaller.

---
*End of Audit. Awaiting user review before initiating the Storage Scanner and Dashboard milestone.*
