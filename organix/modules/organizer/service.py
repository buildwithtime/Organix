"""
Smart File Organizer Service.

Orchestrates dry-run plan generation and safe execution.
Maintains full feature parity with legacy reference implementation file_organizer_v2_2.py.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from organix.core.file_ops import safe_move_file
from organix.core.history import TransactionBatch
from organix.core.safety import safe_folder_name, unique_destination
from organix.modules.organizer.parser import creator_name, display_creator_name
from organix.modules.organizer.rules import (
    OrganizationPlan,
    OrganizationPlanItem,
    parse_extensions_filter,
)


@dataclass
class ExecutionSummary:
    """Summary metrics of an executed organization plan."""
    batch_id: str
    total_planned: int
    moved_count: int
    failed_count: int
    failed_items: list[str] = field(default_factory=list)
    transaction_batch: Optional[TransactionBatch] = None


class OrganizerService:
    """
    Business service for creator-based file organization.
    """

    @staticmethod
    def create_plan(
        folder: str | Path,
        threshold: int = 5,
        extensions_filter: Optional[str | set[str]] = None,
    ) -> OrganizationPlan:
        """
        Scan the target directory non-recursively, group files by creator name,
        and generate a verified movement plan.
        """
        target = Path(folder).resolve()
        if not target.is_dir():
            raise ValueError(f"Invalid directory: {target}")

        if threshold < 1:
            raise ValueError("Threshold must be 1 or greater.")

        if isinstance(extensions_filter, str):
            allowed_exts = parse_extensions_filter(extensions_filter)
        elif isinstance(extensions_filter, set):
            allowed_exts = {e.lower() if e.startswith(".") else "." + e.lower() for e in extensions_filter}
        else:
            allowed_exts = set()

        groups: dict[str, list[Path]] = defaultdict(list)

        # Deliberately scan only direct children (not subfolders) per reference implementation
        for path in target.iterdir():
            if not path.is_file() or path.is_symlink():
                continue
            if allowed_exts and path.suffix.lower() not in allowed_exts:
                continue

            c_name = creator_name(path.name)
            groups[c_name].append(path)

        qualifying = {
            c: files for c, files in groups.items()
            if len(files) >= threshold
        }

        plan = OrganizationPlan(
            target_folder=target,
            threshold=threshold,
            total_files_scanned=sum(len(f) for f in groups.values()),
            total_groups_found=len(groups),
            qualifying_groups_count=len(qualifying),
        )

        for raw_creator, files in sorted(qualifying.items(), key=lambda p: p[0].lower()):
            readable_name = display_creator_name(raw_creator)
            dest_dir = target / safe_folder_name(readable_name)
            for src_file in sorted(files, key=lambda p: p.name.lower()):
                dest_file = unique_destination(dest_dir / src_file.name)
                plan.items.append(
                    OrganizationPlanItem(
                        source=src_file,
                        destination=dest_file,
                        creator_display=readable_name,
                        group_size=len(files),
                    )
                )

        return plan

    @staticmethod
    def execute_plan(
        plan: OrganizationPlan,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        db: Optional[object] = None,
    ) -> ExecutionSummary:
        """
        Execute an approved organization plan with transaction logging and error capture.
        """
        from organix.core.history_db import HistoryDatabase
        database = db or HistoryDatabase()

        batch_id = f"batch-org-{uuid.uuid4().hex[:8]}"
        trans_batch = TransactionBatch(
            batch_id=batch_id,
            module_name="organizer",
            description=f"Organize {len(plan.items)} files in {plan.target_folder}",
        )

        moved = 0
        failed: list[str] = []
        total = len(plan.items)

        for idx, item in enumerate(plan.items, start=1):
            res = safe_move_file(item.source, item.destination, auto_resolve_collision=True)
            if res.success:
                moved += 1
                if res.action:
                    trans_batch.add_action(res.action)
            else:
                failed.append(f"{item.source.name}: {res.error}")

            if progress_callback:
                progress_callback(idx, total, item.source.name)

        # Persist transaction batch in SQLite history
        status_str = "SUCCESS" if not failed else ("PARTIAL" if moved > 0 else "FAILED")
        database.record_batch(trans_batch, initial_status=status_str)

        return ExecutionSummary(
            batch_id=batch_id,
            total_planned=total,
            moved_count=moved,
            failed_count=len(failed),
            failed_items=failed,
            transaction_batch=trans_batch,
        )
