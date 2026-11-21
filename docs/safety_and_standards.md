# Safety Principles & Development Guidelines

Organix is designed to manage user files on disk. Data integrity is the primary requirement. All code written for Organix must adhere to the following strict safety principles:

---

## 1. Safety Principles

### 1.1 Non-Destructive Invariants
1. **Never Overwrite**:
   - Before moving, copying, or renaming any file, verify destination availability.
   - If a file exists at the target path, automatically apply the active collision policy (`unique_destination` incremental counter, skip, or prompt user).
2. **Never Permanently Delete Without Recycle Bin / Trash**:
   - For file removal (such as in Duplicate Finder or Cleanup Assistant), always send files to the Windows Recycle Bin rather than calling raw `os.remove` / `Path.unlink`, unless the user explicitly checks an advanced option with full confirmation.
3. **Always Require Preview Before Execution**:
   - Any bulk mutation (organize, rename, delete) MUST produce an inspectable dry-run plan.
   - The user must explicitly confirm the plan before disk operations begin.
4. **Symlink and Junction Isolation**:
   - Windows directory junctions and symlinks can introduce infinite loops or traverse outside the user's intended scope.
   - Scanners must check `is_symlink()` and skip reparse points unless explicitly configured.
5. **Atomic and Isolated Transactions**:
   - File operations should be recorded sequentially. If an error occurs midway through a batch, the operation logs which files succeeded and which failed, and gives the user the option to revert the completed items.

---

## 2. Windows-Specific File System Rules

- **Reserved Characters**: `< > : " / \ | ? *` and ASCII controls `\x00-\x1f` are strictly illegal in Windows file and directory names.
- **Reserved Device Names**: Windows forbids filenames matching:
  `CON`, `PRN`, `AUX`, `NUL`, `COM1` through `COM9`, `LPT1` through `LPT9` (with or without extensions).
- **Trailing Dots and Spaces**: Windows Explorer and NTFS APIs drop or reject trailing dots and spaces. Names like `"Folder. "` or `"file."` must be stripped and normalized.
- **Path Length Limits**: Long paths (> 260 characters) should use standard `Path.resolve()` or Windows extended prefix `\\?\` where appropriate.

---

## 3. Code Standards & Architecture Guidelines

- **Python Version**: Python 3.10+ compatible (type hints, `match`/`case`, standard library `dataclasses`).
- **Dependencies**: The core application runs on pure Python standard library (`tkinter`, `pathlib`, `shutil`, `re`, `sqlite3`, `dataclasses`, `queue`, `threading`).
- **No UI Imports in Core**: `organix.core` and `organix.modules` must NEVER import `tkinter`, `ttk`, or GUI classes. All communication with UI is done via pure Python return objects, generators, or callbacks.
- **Testing**: Every utility and business rule must have accompanying unit tests in `tests/`.
