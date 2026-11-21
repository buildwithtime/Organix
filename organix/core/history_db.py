"""
SQLite-backed Operation History Database.
Provides ACID transaction logging for all file mutations in Organix.
"""

from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from organix.core.history import FileAction, OperationStatus, OperationType, TransactionBatch


DEFAULT_DB_PATH = Path(os.environ.get("ORGANIX_DATA_DIR", ".")) / ".organix" / "history.db"


class HistoryDatabase:
    """
    Manages SQLite transaction persistence for Organix operations.
    Thread-safe and WAL-mode enabled.
    """

    def __init__(self, db_path: Optional[Path | str] = None):
        if db_path is None:
            self.db_path = DEFAULT_DB_PATH.resolve()
        else:
            self.db_path = Path(db_path).resolve()

        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._get_connection() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS batches (
                    batch_id TEXT PRIMARY KEY,
                    module_name TEXT NOT NULL,
                    description TEXT,
                    created_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    reverted_at TEXT
                );

                CREATE TABLE IF NOT EXISTS actions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_id TEXT NOT NULL,
                    step_order INTEGER NOT NULL,
                    action_type TEXT NOT NULL,
                    source_path TEXT NOT NULL,
                    dest_path TEXT,
                    file_size INTEGER,
                    status TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    error_message TEXT,
                    FOREIGN KEY (batch_id) REFERENCES batches(batch_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS quarantine (
                    quarantine_id TEXT PRIMARY KEY,
                    original_path TEXT NOT NULL,
                    quarantine_path TEXT NOT NULL,
                    file_size INTEGER,
                    sha256 TEXT,
                    quarantined_at TEXT NOT NULL,
                    reason TEXT,
                    restored_at TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_actions_batch ON actions(batch_id);
                CREATE INDEX IF NOT EXISTS idx_batches_created ON batches(created_at DESC);
            """)

    def record_batch(self, batch: TransactionBatch, initial_status: str = "SUCCESS") -> None:
        """Persist a completed or partial transaction batch and all its actions."""
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO batches (batch_id, module_name, description, created_at, status, reverted_at)
                VALUES (?, ?, ?, ?, ?, NULL)
                """,
                (batch.batch_id, batch.module_name, batch.description, batch.created_at, initial_status)
            )

            for order, act in enumerate(batch.actions, start=1):
                conn.execute(
                    """
                    INSERT INTO actions (batch_id, step_order, action_type, source_path, dest_path, file_size, status, timestamp, error_message)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        batch.batch_id,
                        order,
                        act.action_type.value if hasattr(act.action_type, 'value') else str(act.action_type),
                        str(act.source),
                        str(act.destination) if act.destination else None,
                        act.file_size,
                        act.status.value if hasattr(act.status, 'value') else str(act.status),
                        act.timestamp,
                        act.error_message,
                    )
                )

    def update_batch_status(self, batch_id: str, status: str, reverted_at: Optional[str] = None) -> None:
        with self._get_connection() as conn:
            conn.execute(
                "UPDATE batches SET status = ?, reverted_at = ? WHERE batch_id = ?",
                (status, reverted_at, batch_id)
            )

    def get_recent_batches(self, limit: int = 50) -> list[dict]:
        with self._get_connection() as conn:
            cur = conn.execute(
                """
                SELECT b.batch_id, b.module_name, b.description, b.created_at, b.status, b.reverted_at,
                       COUNT(a.id) as action_count
                FROM batches b
                LEFT JOIN actions a ON b.batch_id = a.batch_id
                GROUP BY b.batch_id
                ORDER BY b.created_at DESC
                LIMIT ?
                """,
                (limit,)
            )
            return [dict(row) for row in cur.fetchall()]

    def get_actions_for_batch(self, batch_id: str) -> list[FileAction]:
        with self._get_connection() as conn:
            cur = conn.execute(
                """
                SELECT action_type, source_path, dest_path, file_size, status, timestamp, error_message
                FROM actions
                WHERE batch_id = ?
                ORDER BY step_order ASC
                """,
                (batch_id,)
            )
            actions = []
            for row in cur.fetchall():
                try:
                    act_type = OperationType(row["action_type"])
                except ValueError:
                    act_type = OperationType.MOVE
                try:
                    stat = OperationStatus(row["status"])
                except ValueError:
                    stat = OperationStatus.SUCCESS

                actions.append(
                    FileAction(
                        source=Path(row["source_path"]),
                        destination=Path(row["dest_path"]) if row["dest_path"] else Path(row["source_path"]),
                        action_type=act_type,
                        status=stat,
                        timestamp=row["timestamp"],
                        error_message=row["error_message"],
                        file_size=row["file_size"],
                    )
                )
            return actions

    def record_quarantine(
        self,
        quarantine_id: str,
        original_path: Path,
        quarantine_path: Path,
        file_size: int,
        reason: str = "",
        sha256: Optional[str] = None
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO quarantine (quarantine_id, original_path, quarantine_path, file_size, sha256, quarantined_at, reason)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (quarantine_id, str(original_path), str(quarantine_path), file_size, sha256, now, reason)
            )

    def mark_quarantine_restored(self, quarantine_id: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._get_connection() as conn:
            conn.execute(
                "UPDATE quarantine SET restored_at = ? WHERE quarantine_id = ?",
                (now, quarantine_id)
            )

    def get_active_quarantined(self) -> list[dict]:
        with self._get_connection() as conn:
            cur = conn.execute(
                """
                SELECT quarantine_id, original_path, quarantine_path, file_size, sha256, quarantined_at, reason
                FROM quarantine
                WHERE restored_at IS NULL
                ORDER BY quarantined_at DESC
                """
            )
            return [dict(row) for row in cur.fetchall()]
