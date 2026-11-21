# Organix System Architecture Proposal

## 1. Architectural Principles

1. **Offline-First & Self-Contained**:
   - Zero required external network calls, cloud services, telemetry, or account logins.
   - Built with the Python Standard Library as the foundation, allowing zero-dependency execution.
2. **Layered Separation of Concerns**:
   - Strict boundary between Core System, Feature Modules, and UI Presentation.
   - Core domain logic has **no UI dependencies** (`tkinter` is never imported in `organix.core` or `organix.modules.*.parser/rules`).
3. **Safety By Design**:
   - All disk mutations are preceded by an explicit **Dry-Run Inspection Plan**.
   - No overwriting by default; safe collision resolution.
   - File transactions are recorded into an **Operation Ledger** to enable auditability and undo.
4. **Responsive Execution**:
   - Long-running disk scans and batch file operations run in background worker threads with thread-safe UI updates via queues.

---

## 2. Layered Architecture Diagram

```
+-----------------------------------------------------------------------+
|                            USER INTERFACE                              |
|   +---------------------------------------------------------------+   |
|   |         Organix Shell (MainWindow / Navigation Sidebar)        |   |
|   +---------------------------------------------------------------+   |
|   | [Scanner] [Organizer] [Renamer] [Duplicates] [Cleanup] [Undo] |   |
+-----------------------------------------------------------------------+
                                   |
                                   v  (Events, Actions, Progress Callbacks)
+-----------------------------------------------------------------------+
|                           FEATURE MODULES                             |
|  - Storage Scanner         - Bulk Renaming Studio  - Folder Compare   |
|  - Intelligence Dashboard  - Duplicate Finder      - Operation History|
|  - Smart File Organizer    - Cleanup Assistant     - Undo Service     |
|                                                                       |
|  * Each module generates: Plan -> Verification -> ExecutionRequest    |
+-----------------------------------------------------------------------+
                                   |
                                   v  (Operations, Rules, Models)
+-----------------------------------------------------------------------+
|                             CORE ENGINE                               |
|  +--------------------+  +--------------------+  +-----------------+  |
|  |   Scanner Engine   |  |   File Operations  |  |  Safety Engine  |  |
|  | - Recursive/Flat   |  | - Atomic Move      |  | - Sanitize name |  |
|  | - Filter pipelines |  | - Safe Copy        |  | - Collision res.|  |
|  | - Metadata extract |  | - Send to Trash    |  | - Reparse check |  |
|  +--------------------+  +--------------------+  +-----------------+  |
|  +--------------------+  +--------------------+                       |
|  |  Transaction Log   |  |  Undo Coordinator  |                       |
|  | - SQLite / JSONL   |  | - Rollback actions |                       |
|  +--------------------+  +--------------------+                       |
+-----------------------------------------------------------------------+
                                   |
                                   v
+-----------------------------------------------------------------------+
|                    LOCAL FILE SYSTEM (Windows / OS)                   |
+-----------------------------------------------------------------------+
```

---

## 3. Core Engine Components (`organix.core`)

### 3.1 `safety.py` (The Safety Guard)
Enforces safety invariants across all modules:
- **Path Sanitization**: Filters Windows-reserved characters (`< > : " / \ | ? *`) and control codes (0x00-0x1F), removes trailing dots and whitespace, and detects reserved DOS filenames (`CON`, `PRN`, `AUX`, `NUL`, `COM1-9`, `LPT1-9`).
- **Collision Protection**: Evaluates destination availability. Supports `INCREMENTAL` (e.g. `file (1).ext`), `SKIP`, or `RAISE`.
- **Symlink & Junction Boundary Guard**: Detects Windows symlinks and junction points (`os.path.islink` and reparse points) to prevent circular traversal and escaping designated root folders.
- **Permission & Write Verification**: Pre-checks folder write access before executing batches.

### 3.2 `scanner.py` (Non-Blocking Scanner)
- Scans directory paths yielding standardized `FileItem` dataclass objects.
- Supports depth controls: `depth=1` (flat, as in legacy organizer) or `depth=N` / unbounded recursive.
- Filter criteria: file extensions, minimum/maximum size, date ranges, hidden/system attributes.

### 3.3 `file_ops.py` (Managed File Operations)
- Wraps file operations (`move`, `copy`, `rename`, `trash`).
- Emits events for progress tracking: `on_item_started`, `on_item_completed`, `on_item_failed`.
- Hooks directly into the `TransactionManager` to record each success for undo.

### 3.4 `history.py` (Transaction & Undo Ledger)
- Maintains a persistent local transaction journal.
- Records:
  - `batch_id`: UUID of the operation batch.
  - `timestamp`: ISO-8601 creation time.
  - `action`: `MOVE`, `RENAME`, `COPY`, `DELETE`.
  - `source_path`: Original path.
  - `dest_path`: Destination path.
  - `status`: `SUCCESS`, `FAILED`, `ROLLED_BACK`.
  - `file_size`, `sha256`: Optional verification hashes.
- Provides `rollback_batch(batch_id)` to revert moves/renames safely in reverse order.

---

## 4. UI Framework Strategy

### Evaluation: Tkinter + TTK vs. Alternatives

| Framework | Pros | Cons | Decision |
| :--- | :--- | :--- | :--- |
| **Tkinter + TTK** (Python Standard) | • Zero external dependencies<br>• 100% offline, guaranteed in any Windows Python<br>• Extremely lightweight (instant startup)<br>• PyInstaller builds are small (~12-18 MB) and reliable | • Default Windows 95 look if unstyled | **Selected Foundation**: Standard `ttk` with modern Windows themes (`winnative` / `vista` / custom `ttk.Style` styling) for baseline reliability. |
| **ttkbootstrap / CustomTkinter** | • Modern dark/light UI out of the box | • Extra external dependency<br>• Can have edge-case DPI/scaling bugs on some Windows installs | Optional progressive enhancement: Core UI architecture uses standard ttk protocol; drop-in theme enhancement can be added without altering business logic. |
| **PyQt6 / PySide6** | • Rich widget ecosystem | • Heavy weight (~80-120 MB distributable)<br>• LGPL/GPL licensing considerations | Rejected: Overkill for offline file management platform; adds massive binary overhead. |

---

## 5. Concurrency & Threading Model
- **UI Thread**: Handles user input, window events, rendering Treeview tables and charts.
- **Worker Thread**: `threading.Thread(daemon=True)` executes scanning, hashing, duplicate detection, and file operations.
- **Communication**: Thread-safe `queue.Queue` delivers status updates, item progress, and completion events to the UI via `root.after(50, check_queue)`. The UI remains 100% responsive without freezing during large operations.
