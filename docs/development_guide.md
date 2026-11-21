# Organix Developer & Testing Guide

## 1. Environment Setup

Organix is designed to be offline-first and requires no external third-party dependencies to run.
Minimum required Python version: **Python 3.10+** (Tested on Python 3.11).

### Running Unit Tests

Organix includes a self-contained unit test suite that can be run with Python's built-in `unittest` runner or with `pytest`.

#### Using Python Built-in `unittest` (Zero dependencies required):
```powershell
python -m unittest discover -s tests -v
```

#### Using `pytest` (Optional dev dependency):
```powershell
pip install -r requirements-dev.txt
pytest -v
```

---

## 2. Project Directory Organization

```
Organix/
├── original/                      # Legacy reference code (DO NOT MODIFY)
│   └── file_organizer_v2_2.py
├── organix/                       # Source code package
│   ├── __init__.py
│   ├── core/                      # Core platform engine (no UI dependencies)
│   │   ├── __init__.py
│   │   ├── exceptions.py          # Custom domain exceptions
│   │   ├── safety.py              # Name sanitization, collision & symlink protection
│   │   ├── scanner.py             # File scanning engine
│   │   ├── file_ops.py            # Safe disk operations (move, copy, trash)
│   │   └── history.py             # Operation ledger and undo models
│   ├── modules/                   # Individual feature modules
│   │   ├── __init__.py
│   │   └── organizer/             # Smart File Organizer (Creator-based & rules)
│   │       ├── __init__.py
│   │       ├── parser.py          # Creator & surname extraction logic
│   │       ├── rules.py           # Grouping & threshold evaluation
│   │       └── service.py         # Organizer planning & orchestration
│   └── ui/                        # Presentation layer (Tkinter / TTK)
│       ├── __init__.py
│       ├── app.py                 # Shell window and navigation
│       └── views/                 # Module-specific panels
├── tests/                         # Automated test suite
│   ├── __init__.py
│   ├── conftest.py                # Fixtures and test helpers
│   └── unit/
│       ├── __init__.py
│       ├── test_legacy_parser.py  # Parity tests with original implementation
│       ├── test_safety.py         # Collision and path safety tests
│       └── test_history.py        # Transaction logging tests
├── docs/                          # Architectural and reference documentation
│   ├── architecture.md
│   ├── legacy_analysis.md
│   ├── roadmap.md
│   ├── safety_and_standards.md
│   └── development_guide.md
├── pyproject.toml                 # Standard packaging configuration
├── requirements-dev.txt           # Development dependencies (pytest, ruff, pyinstaller)
├── .gitignore                     # Git ignore rules
└── README.md                      # Project overview
```

---

## 3. Packaging for Windows (PyInstaller)

To compile the application into a standalone Windows executable (`Organix.exe`):

1. Install PyInstaller:
   ```powershell
   pip install pyinstaller
   ```
2. Build executable:
   ```powershell
   pyinstaller --noconfirm --onedir --windowed --name "Organix" organix/main.py
   ```
*(A dedicated `organix.spec` will be provided during Phase 7 to embed icons, metadata, and optimize runtime size).*
