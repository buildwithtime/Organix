"""
Shared pytest and unittest fixtures and helpers.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Generator


class TempWorkspace:
    """Context manager and helper for isolated filesystem tests."""
    def __init__(self):
        self.temp_dir = Path(tempfile.mkdtemp(prefix="organix_test_"))

    def __enter__(self) -> TempWorkspace:
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def __truediv__(self, other: str) -> Path:
        return self.temp_dir / other

    def create_file(self, relative_path: str, content: str = "test content") -> Path:
        p = self.temp_dir / relative_path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return p
