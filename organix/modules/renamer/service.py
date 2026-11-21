"""
Bulk Rename Service: Plan generation, collision pre-checking, and transaction-safe execution.
"""

from __future__ import annotations

import os
import shutil
import uuid
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from organix.core.history import FileAction, OperationStatus, OperationType, TransactionBatch
from organix.core.history_db import HistoryDatabase
from organix.modules.renamer.rules import RenameRule, transform_filename


@dataclass
class RenamePlanItem:
    source_path: Path
    original_name: str
    new_name: str
    new_path: Path
    has_change: bool
    collision_warning: Optional[str] = None
    file_size: int = 0


@dataclass
class RenamePlan:
    target_folder: Path
    items: list[RenamePlanItem] = field(default_factory=list)
    has_collisions: bool = False
    total_files: int = 0
    changed_count: int = 0

    @property
    def is_safe_to_execute(self) -> bool:
        return not self.has_collisions and self.changed_count > 0


@dataclass
class RenameExecutionResult:
    batch_id: str
    total_planned: int
    renamed_count: int
    failed_count: int
    auto_rolled_back: bool = False
    errors: list[str] = field(default_factory=list)


class RenamerService:
    """
    Coordinates dry-run plan generation and execution for bulk file renames.
    """

    @staticmethod
    def generate_plan(
        folder: str | Path,
        rules: list[RenameRule],
        extension_filter: Optional[set[str]] = None,
    ) -> RenamePlan:
        """
        Generate a dry-run preview and perform rigorous collision detection.
        """
        target = Path(folder).resolve()
        if not target.is_dir():
            raise ValueError(f"Directory does not exist: {target}")

        files: list[Path] = []
        for entry in target.iterdir():
            if not entry.is_file() or entry.is_symlink():
                continue
            # Skip hidden files and internal database / lock files
            if entry.name.startswith(".") or entry.suffix.lower() in (".db", ".db-wal", ".db-shm"):
                continue
            if extension_filter and entry.suffix.lower() not in extension_filter:
                continue
            files.append(entry)

        files.sort(key=lambda p: p.name.lower())

        plan = RenamePlan(target_folder=target, total_files=len(files))
        new_names_counter = Counter()

        # Step 1: Compute transformed names
        for idx, file_path in enumerate(files, start=1):
            orig_name = file_path.name
            new_name = transform_filename(orig_name, rules, sequence_index=idx)
            new_path = target / new_name
            has_change = orig_name != new_name

            if has_change:
                plan.changed_count += 1
                new_names_counter[new_name.lower()] += 1

            size = 0
            try:
                size = file_path.stat().st_size
            except OSError:
                pass

            plan.items.append(
                RenamePlanItem(
                    source_path=file_path,
                    original_name=orig_name,
                    new_name=new_name,
                    new_path=new_path,
                    has_change=has_change,
                    file_size=size,
                )
            )

        # Step 2: Check for collisions
        # A. Internal Collision: Two files being renamed to the exact same target name
        # B. Disk Collision: New name already exists on disk and is not the same physical file
        for item in plan.items:
            if not item.has_change:
                continue

            target_lower = item.new_name.lower()

            # Internal duplicate target collision
            if new_names_counter[target_lower] > 1:
                item.collision_warning = "COLLISION: Duplicate target name in batch"
                plan.has_collisions = True
                continue

            # Disk collision: file exists on disk
            if item.new_path.exists():
                # On Windows NTFS, case-only renames (e.g. file.txt -> FILE.TXT) are allowed
                if item.new_path.resolve() == item.source_path.resolve():
                    pass
                else:
                    item.collision_warning = "COLLISION: Target filename already exists on disk"
                    plan.has_collisions = True

        return plan

    @staticmethod
    def execute_plan(
        plan: RenamePlan,
        db: Optional[HistoryDatabase] = None,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
    ) -> RenameExecutionResult:
        """
        Execute an approved rename plan with transaction logging and atomic rollback on failure.
        """
        if not plan.is_safe_to_execute:
            raise ValueError("Plan contains collisions or has no changes. Cannot execute.")

        database = db or HistoryDatabase()
        batch_id = f"batch-rename-{uuid.uuid4().hex[:8]}"

        trans_batch = TransactionBatch(
            batch_id=batch_id,
            module_name="renamer",
            description=f"Bulk renamed {plan.changed_count} files in {plan.target_folder.name}",
        )

        successful_steps: list[tuple[Path, Path]] = []
        errors: list[str] = []

        total_changed = plan.changed_count
        step_idx = 0

        for item in plan.items:
            if not item.has_change:
                continue

            step_idx += 1
            src = item.source_path
            dst = item.new_path

            # Handle Windows case-only rename via temporary bridge name
            is_case_only = src.name.lower() == dst.name.lower() and src.name != dst.name
            bridge_path = src.with_name(f".org_tmp_{uuid.uuid4().hex[:6]}_{src.name}")

            action = FileAction(
                source=src,
                destination=dst,
                action_type=OperationType.RENAME,
                status=OperationStatus.PENDING,
                file_size=item.file_size,
            )

            try:
                if is_case_only:
                    shutil.move(str(src), str(bridge_path))
                    shutil.move(str(bridge_path), str(dst))
                else:
                    shutil.move(str(src), str(dst))

                action.status = OperationStatus.SUCCESS
                trans_batch.add_action(action)
                successful_steps.append((src, dst))

            except Exception as exc:
                action.status = OperationStatus.FAILED
                action.error_message = str(exc)
                trans_batch.add_action(action)
                errors.append(f"{src.name}: {exc}")

                # Rollback previously renamed files in reverse order!
                for s, d in reversed(successful_steps):
                    try:
                        if d.exists():
                            shutil.move(str(d), str(s))
                    except Exception:
                        pass

                database.record_batch(trans_batch, initial_status="FAILED_ROLLED_BACK")
                return RenameExecutionResult(
                    batch_id=batch_id,
                    total_planned=total_changed,
                    renamed_count=0,
                    failed_count=len(errors),
                    auto_rolled_back=True,
                    errors=errors,
                )

            if progress_callback:
                progress_callback(step_idx, total_changed, dst.name)

        database.record_batch(trans_batch, initial_status="SUCCESS")
        return RenameExecutionResult(
            batch_id=batch_id,
            total_planned=total_changed,
            renamed_count=len(successful_steps),
            failed_count=0,
            auto_rolled_back=False,
            errors=[],
        )
