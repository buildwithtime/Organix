# Organix

> A professional, offline-first Windows desktop platform to scan, understand, organize, rename, compare, clean, and manage files.

---

## 1. Project Overview

**Organix** is the modular evolution of the standalone reference script `original/file_organizer_v2_2.py`. Rather than a simple one-off file sorter, Organix is designed as an extensible, safe, and robust Windows desktop utility suitable for GitHub distribution and standalone PyInstaller `.exe` packaging.

### Core Tenets
- **100% Offline-First**: Zero mandatory cloud dependencies, APIs, accounts, or telemetry. Runs completely on local hardware.
- **Strict Data Safety**:
  - Zero unintentional file overwriting (collision resolution).
  - Explicit dry-run previews before any file movement, rename, or deletion.
  - Non-destructive deletion (Windows Recycle Bin rather than permanent unlink).
  - Infinite recursion protection against symbolic links and directory junctions.
  - Audit logging with operation rollback (Undo) support.
- **Modular Architecture**: Clean separation between core file systems, business domain rules, and presentation UI.

---

## 2. Planned Modules

Organix is structured across 10 distinct, phased modules:

1. **Storage Scanner**: Deep, high-speed directory inspection with filtering and recursion limits.
2. **File Intelligence Dashboard**: Storage analytics, file type categorization, and capacity insights.
3. **Smart File Organizer**: Creator-based parsing, smart date/ID detection, surname heuristics, and rule-based grouping.
4. **Bulk Renaming Studio**: Sequence numbering, regex replacement, case transformation, and live previews.
5. **Duplicate Finder**: Multi-stage byte and hash (SHA-256) duplicate identification with Recycle Bin cleanup.
6. **Intelligent Cleanup Assistant**: Identification of stale temp files, empty folders, and orphaned files.
7. **Folder Comparison**: Two-way directory differential analysis.
8. **File Operation History**: Persistent transaction ledger of all performed operations.
9. **Undo Engine**: Reversible rollbacks for supported move and rename batches.
10. **Settings and Preferences**: Local persistence for rules, filters, custom surnames, and themes.

---

## 3. Directory Layout

```
Organix/
├── original/                      # Read-only legacy reference implementation
│   └── file_organizer_v2_2.py
├── organix/                       # Modular source code
│   ├── core/                      # File operations, safety, scanner, and undo models
│   ├── modules/                   # Individual feature modules (organizer, renamer, etc.)
│   └── ui/                        # Presentation shell and views
├── tests/                         # Unit and integration test suite
│   ├── conftest.py
│   └── unit/
├── docs/                          # Architecture, roadmap, legacy analysis, and guides
│   ├── architecture.md
│   ├── legacy_analysis.md
│   ├── roadmap.md
│   ├── safety_and_standards.md
│   └── development_guide.md
├── pyproject.toml                 # Package configuration
├── requirements-dev.txt           # Optional development tools
├── .gitignore                     # Git ignore rules
└── README.md
```

---

## 4. Getting Started & Testing

### Running Tests (Zero external dependencies)
```powershell
python -m unittest discover -s tests -v
```

### Installing Dev Dependencies (Optional)
```powershell
pip install -r requirements-dev.txt
pytest -v
```

---

## 5. Development Phases

See [docs/roadmap.md](docs/roadmap.md) for full phase specifications and delivery milestones.
All work progresses in small, test-verified phases with user approval at each milestone.
