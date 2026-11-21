"""
Quarantine & Restore Manager.
Isolates suspicious or flagged files into a safe vault with full recovery manifests.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from organix.core.file_ops import safe_move_file, trash_file
from organix.core.history_db import HistoryDatabase
from organix.core.safety import unique_destination


DEFAULT_QUARANTINE_DIR = Path(os.environ.get("ORGANIX_DATA_DIR", ".")) / ".organix" / "quarantine"


@dataclass
class QuarantineRecord:
    quarantine_id: str
    original_path: Path
    quarantine_path: Path
    file_size: int
    quarantined_at: str
    reason: str = ""
    sha256: Optional[str] = None


class QuarantineManager:
    """
    Manages non-destructive file quarantine and restoration.
    """

    def __init__(
        self,
        quarantine_dir: Optional[Path | str] = None,
        db: Optional[HistoryDatabase] = None
    ):
        if quarantine_dir is None:
            self.quarantine_dir = DEFAULT_QUARANTINE_DIR.resolve()
        else:
            self.quarantine_dir = Path(quarantine_dir).resolve()

        self.quarantine_dir.mkdir(parents=True, exist_ok=True)
        self.db = db or HistoryDatabase()

    @staticmethod
    def _compute_sha256(path: Path) -> str:
        h = hashlib.sha256()
        try:
            with open(path, "rb") as f:
                while chunk := f.read(65536):
                    h.update(chunk)
            return h.hexdigest()
        except OSError:
            return ""

    def quarantine_file(self, target: Path | str, reason: str = "") -> QuarantineRecord:
        """Move a file into the quarantine vault and record its manifest."""
        src = Path(target).resolve()
        if not src.exists() or not src.is_file():
            raise FileNotFoundError(f"File not found: {src}")

        q_id = f"q-{uuid.uuid4().hex[:12]}"
        vault_dest = self.quarantine_dir / f"{q_id}_{src.name}"

        file_size = src.stat().st_size
        sha = self._compute_sha256(src)

        # Move to vault
        shutil.move(str(src), str(vault_dest))

        self.db.record_quarantine(
            quarantine_id=q_id,
            original_path=src,
            quarantine_path=vault_dest,
            file_size=file_size,
            reason=reason,
            sha256=sha
        )

        return QuarantineRecord(
            quarantine_id=q_id,
            original_path=src,
            quarantine_path=vault_dest,
            file_size=file_size,
            quarantined_at="",
            reason=reason,
            sha256=sha
        )

    def list_active(self) -> list[QuarantineRecord]:
        """Fetch all active (unrestored) quarantined records."""
        rows = self.db.get_active_quarantined()
        records = []
        for r in rows:
            records.append(
                QuarantineRecord(
                    quarantine_id=r["quarantine_id"],
                    original_path=Path(r["original_path"]),
                    quarantine_path=Path(r["quarantine_path"]),
                    file_size=r["file_size"],
                    quarantined_at=r["quarantined_at"],
                    reason=r.get("reason", ""),
                    sha256=r.get("sha256")
                )
            )
        return records

    def restore_file(self, quarantine_id: str) -> Path:
        """Safely restore a quarantined file to its original location."""
        rows = self.db.get_active_quarantined()
        match = next((r for r in rows if r["quarantine_id"] == quarantine_id), None)
        if not match:
            raise KeyError(f"Quarantine record not found or already restored: {quarantine_id}")

        vault_file = Path(match["quarantine_path"])
        orig_file = Path(match["original_path"])

        if not vault_file.exists():
            raise FileNotFoundError(f"Vault file missing: {vault_file}")

        orig_file.parent.mkdir(parents=True, exist_ok=True)
        final_dest = orig_file
        if orig_file.exists():
            final_dest = unique_destination(orig_file)

        shutil.move(str(vault_file), str(final_dest))
        self.db.mark_quarantine_restored(quarantine_id)
        return final_dest

    def delete_quarantined(self, quarantine_id: str) -> bool:
        """Send a quarantined file to the Windows Recycle Bin."""
        rows = self.db.get_active_quarantined()
        match = next((r for r in rows if r["quarantine_id"] == quarantine_id), None)
        if not match:
            return False

        vault_file = Path(match["quarantine_path"])
        if vault_file.exists():
            trash_res = trash_file(vault_file)
            if not trash_res.success:
                return False

        self.db.mark_quarantine_restored(quarantine_id)
        return True
