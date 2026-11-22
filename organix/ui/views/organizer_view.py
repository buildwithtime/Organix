"""
Modern Smart File Organizer View Panel.
Thread-safe background analysis and movement execution with chunked preview loading.
"""

from __future__ import annotations

import os
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from organix.modules.organizer.rules import OrganizationPlan
from organix.modules.organizer.service import ExecutionSummary, OrganizerService
from organix.ui.worker import AsyncWorker, chunked_tree_insert


class OrganizerView(ttk.Frame):
    """
    Smart File Organizer Workspace.
    Automates creator-based sorting with non-blocking analysis and atomic execution.
    """

    def __init__(self, parent: ttk.Widget, service: Optional[OrganizerService] = None):
        super().__init__(parent)
        self.service = service or OrganizerService()
        self.worker = AsyncWorker(self)

        self.folder_var = tk.StringVar(value=os.getcwd())
        self.threshold_var = tk.StringVar(value="5")
        self.extensions_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Select folder containing media files and click '1. Analyze / Preview'.")

        self.current_plan: Optional[OrganizationPlan] = None

        self._build_ui()

    def _build_ui(self):
        container = ttk.Frame(self, padding=16)
        container.pack(fill="both", expand=True)

        # 1. Page Header
        header = ttk.Frame(container)
        header.pack(fill="x", pady=(0, 12))
        ttk.Label(header, text="Smart File Organizer", style="PageTitle.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Group media files automatically by creator handle and common surname heuristics",
            style="PageSubtitle.TLabel"
        ).pack(anchor="w", pady=(2, 0))

        # 2. Controls Card
        card = ttk.LabelFrame(container, text="Target Folder & Grouping Rules", style="Card.TLabelframe", padding=12)
        card.pack(fill="x", pady=(0, 10))

        # Row 1: Folder
        r1 = ttk.Frame(card, style="Surface.TFrame")
        r1.pack(fill="x", pady=(0, 8))
        ttk.Label(r1, text="Target Folder:", style="CardTitle.TLabel", width=14).pack(side="left")
        ttk.Entry(r1, textvariable=self.folder_var, font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(r1, text="Browse...", command=self._browse).pack(side="left")

        # Row 2: Parameters & Action Buttons
        r2 = ttk.Frame(card, style="Surface.TFrame")
        r2.pack(fill="x")

        ttk.Label(r2, text="Min Files/Creator:").pack(side="left", padx=(0, 6))
        ttk.Spinbox(r2, from_=1, to=999, textvariable=self.threshold_var, width=5).pack(side="left", padx=(0, 16))

        ttk.Label(r2, text="Extensions:").pack(side="left", padx=(0, 6))
        ttk.Entry(r2, textvariable=self.extensions_var, width=18).pack(side="left", padx=(0, 6))
        ttk.Label(r2, text="(blank = all)", style="Muted.TLabel").pack(side="left", padx=(0, 20))

        self.btn_analyze = ttk.Button(r2, text="1. Analyze / Preview", style="Primary.TButton", command=self._analyze)
        self.btn_analyze.pack(side="left", padx=(0, 8))

        self.btn_move = ttk.Button(r2, text="2. Move Files into Folders", command=self._move_files, state="disabled")
        self.btn_move.pack(side="left")

        # 3. Progress bar
        self.progress_bar = ttk.Progressbar(container, mode="indeterminate")
        self.progress_bar.pack(fill="x", pady=(0, 4))
        self.lbl_status = ttk.Label(container, textvariable=self.status_var, style="PageSubtitle.TLabel")
        self.lbl_status.pack(anchor="w", pady=(0, 8))

        # 4. Preview Table
        tbl_card = ttk.LabelFrame(container, text="Planned File Organization Preview", style="Card.TLabelframe", padding=10)
        tbl_card.pack(fill="both", expand=True)

        columns = ("creator", "count", "filename", "destination")
        self.table = ttk.Treeview(tbl_card, columns=columns, show="headings", height=12)
        self.table.heading("creator", text="Creator Name")
        self.table.heading("count", text="Group Size")
        self.table.heading("filename", text="Source Filename")
        self.table.heading("destination", text="Destination Folder")

        self.table.column("creator", width=180, anchor="w")
        self.table.column("count", width=90, anchor="center")
        self.table.column("filename", width=380, anchor="w")
        self.table.column("destination", width=380, anchor="w")

        vsb = ttk.Scrollbar(tbl_card, orient="vertical", command=self.table.yview)
        hsb = ttk.Scrollbar(tbl_card, orient="horizontal", command=self.table.xview)
        self.table.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.table.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        tbl_card.rowconfigure(0, weight=1)
        tbl_card.columnconfigure(0, weight=1)

    def _browse(self):
        selected = filedialog.askdirectory(initialdir=self.folder_var.get())
        if selected:
            self.folder_var.set(selected)

    def _analyze(self):
        folder_text = self.folder_var.get().strip()
        if not folder_text or not Path(folder_text).is_dir():
            messagebox.showerror("Folder Required", "Please select a valid directory.")
            return

        try:
            threshold = int(self.threshold_var.get().strip())
            if threshold < 1:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid Threshold", "Enter a positive number for threshold.")
            return

        raw_exts = self.extensions_var.get().strip()
        self.btn_analyze.config(state="disabled")
        self.btn_move.config(state="disabled")
        self.progress_bar.start(10)
        self.status_var.set("Analyzing files in background...")

        def _task(cancel_event, queue):
            return self.service.create_plan(
                folder=folder_text,
                threshold=threshold,
                extensions_filter=raw_exts
            )

        self.worker.start(
            target=_task,
            on_complete=self._on_plan_ready,
            on_error=self._on_plan_error,
            thread_name="OrganixOrganizerPlanWorker"
        )

    def _on_plan_ready(self, plan: OrganizationPlan):
        self.progress_bar.stop()
        self.btn_analyze.config(state="normal")
        self.current_plan = plan

        for item in self.table.get_children():
            self.table.delete(item)

        rows = [
            (item.creator_display, item.group_size, item.source_name, item.destination_folder)
            for item in plan.items
        ]
        chunked_tree_insert(self.table, rows, chunk_size=50)

        self.status_var.set(
            f"Scanned {plan.total_files_scanned} files | {plan.qualifying_groups_count} creator groups meet threshold | "
            f"{plan.planned_count} files ready to organize."
        )
        self.btn_move.config(state="normal" if not plan.is_empty else "disabled")

        if plan.is_empty:
            messagebox.showinfo(
                "Analysis Complete",
                f"No creator group met the threshold of {plan.threshold} files.\nNo files were moved."
            )

    def _on_plan_error(self, err_msg: str):
        self.progress_bar.stop()
        self.btn_analyze.config(state="normal")
        self.btn_move.config(state="disabled")
        self.status_var.set(f"Analysis failed: {err_msg}")
        messagebox.showerror("Analysis Error", err_msg)

    def _move_files(self):
        if not self.current_plan or self.current_plan.is_empty:
            return

        plan = self.current_plan
        confirm = messagebox.askyesno(
            "Confirm File Movement",
            f"Move {plan.planned_count} file(s) into creator folders?\n\n"
            "Safety: Existing files will NEVER be overwritten (numbered unique names applied automatically).\n"
            "This operation can be undone via the History & Undo workspace.",
        )
        if not confirm:
            return

        self.btn_analyze.config(state="disabled")
        self.btn_move.config(state="disabled")
        self.progress_bar.start(10)
        self.status_var.set(f"Moving {plan.planned_count} files in background...")

        def _exec_task(cancel_event, queue):
            return self.service.execute_plan(plan)

        self.worker.start(
            target=_exec_task,
            on_complete=self._on_move_complete,
            on_error=self._on_move_error,
            thread_name="OrganixOrganizerExecWorker"
        )

    def _on_move_complete(self, summary: ExecutionSummary):
        self.progress_bar.stop()
        self.btn_analyze.config(state="normal")
        self.btn_move.config(state="disabled")
        self.current_plan = None

        for item in self.table.get_children():
            self.table.delete(item)

        msg = f"Successfully organized {summary.moved_count} file(s)."
        if summary.failed_count > 0:
            msg += f" {summary.failed_count} file(s) failed."
            messagebox.showwarning("Movement Finished with Warnings", msg + "\n\n" + "\n".join(summary.failed_items[:10]))
        else:
            messagebox.showinfo("Organization Complete", msg)

        self.status_var.set(msg + " Click '1. Analyze / Preview' to scan for new files.")

    def _on_move_error(self, err_msg: str):
        self.progress_bar.stop()
        self.btn_analyze.config(state="normal")
        self.status_var.set(f"Movement error: {err_msg}")
        messagebox.showerror("Error", err_msg)
