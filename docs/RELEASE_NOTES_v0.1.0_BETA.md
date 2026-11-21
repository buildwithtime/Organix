# Organix v0.1.0-beta — Release Notes

**Release**: Organix v0.1.0-beta  
**Target Platform**: Windows 10 / Windows 11 (64-bit)  
**Distribution**: Portable One-Folder Standalone Application (`Organix_v0.1.0_Windows_x64.zip`)  
**Offline-First**: 100% self-contained, no internet access, cloud APIs, accounts, or telemetry required.

---

## What is Organix?

Organix is a modular desktop file management platform designed for safe, high-speed disk operations on Windows. It combines non-blocking storage diagnostics, creator-based file organization, collision-safe bulk renaming, and an audit-logged undo engine.

---

## Included Workspaces

### 1. 📊 Storage Scanner & File Intelligence Dashboard
- High-speed directory scanner powered by Python's native `os.scandir` (Win32 `FindFirstFileW` in C; 5,000–30,000 files/sec).
- Real-time proportional multi-category visual storage bar.
- Automatic file taxonomy mapping (Images, Videos, Audio, Documents, Archives, Code & Data, Executables, System/Temp).
- Memory-bounded Top-50 largest file detection using streaming min-heaps (`heapq`).
- Non-blocking execution with live cancellation and symlink/junction cycle prevention.

### 2. 📁 Smart File Organizer
- Refactored from the proven reference implementation (`file_organizer_v2_2.py`) with 100% feature parity.
- Creator handle extraction via date markers (`_YYYY-MM-DD_`) and 10-digit ID markers.
- Indian and common surname splitting heuristics (38 common surnames recognized).
- Threshold grouping filter and extension filters.
- Guaranteed collision resolution: auto-numbers conflicting destination files (`file (1).ext`) to ensure zero overwriting.
- Two-step execution: Dry-Run Inspection $\rightarrow$ User Confirmation $\rightarrow$ Atomic Movement.

### 3. ✏️ Bulk Rename Studio
- Multi-rule transformations:
  - Find & Replace (plain text and regex)
  - Prefix & Suffix addition
  - Letter Casing (`Title Case`, `lowercase`, `UPPERCASE`, `camelCase`)
  - Sequence Numbering (`start`, `padding`, prefix)
  - Date Stamping
- Pre-execution collision detection: blocks execution if internal batch duplicates or disk filename conflicts are detected.
- Windows NTFS case-only rename support (`file.txt` $\rightarrow$ `FILE.txt`) via intermediate bridge names.
- Automatic safety rollback: if an operation fails midway, all changes in that batch are instantly reverted.

### 4. 📜 Operation History, Undo & Quarantine Vault
- SQLite transaction ledger (WAL mode) persistently recording every file mutation.
- One-click reversible batch undo in reverse chronological order.
- Quarantine Vault: safely isolates suspicious files, calculates SHA-256 hashes, and allows one-click restoration or safe routing to the Windows Recycle Bin.
- Windows Recycle Bin integration (`send2trash`): zero permanent unrecoverable file deletions.

---

## Installation & Running

### Option A: Portable Standalone (No Python Required)
1. Download `Organix_v0.1.0_Windows_x64.zip`.
2. Extract the archive to any folder (e.g. `C:\Tools\Organix` or Desktop).
3. Double-click `Organix.exe` inside the extracted `Organix` folder.
4. Organix launches instantly with zero setup, external DLL downloads, or administrator privileges required.

### Option B: Running from Source
```powershell
# Clone or navigate to the repository
git clone https://github.com/.../Organix.git
cd Organix

# Install dependencies (only send2trash is required)
pip install send2trash

# Launch Organix
python -m organix.main
```

---

## Verified Safety Invariants

- **Zero Overwriting**: Conflicting destination paths automatically append `(1)`, `(2)`, etc.
- **No Unrecoverable Deletions**: File removal uses the native Windows Recycle Bin.
- **Startup File Safety**: Launching Organix performs zero disk mutations; user folders remain strictly untouched.
- **Symlink Protection**: Loop detection stops infinite junction traversal on Windows NTFS.
- **Rollback Guarantee**: Failed multi-file batches automatically restore moved files.

---

## Dependency & License Audit

| Package | Version | License | Commercial / Public Safe? |
| :--- | :--- | :--- | :--- |
| **Python Standard Library** | 3.11.9 | Python Software Foundation (PSF) | Yes |
| **send2trash** | 2.2.0 | BSD 3-Clause | Yes |
| **PyInstaller (Build Tool)** | 6.12.0 | GPLv2 with Special Exception | Yes (Permits commercial/closed distribution) |
