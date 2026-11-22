"""
Modern Folder Comparison & Synchronization View Panel.
Thread-safe background recursive folder diffing, hash verification, and safe mirror sync.
"""

from __future__ import annotations

import os
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from organix.core.taxonomy import format_size
from organix.modules.compare.service import (
    ComparisonStatus,
    FileDiffItem,
    FolderComparer,
    FolderComparisonReport,
)
from organix.ui.worker import AsyncWorker, chunked_tree_insert


class CompareView(ttk.Frame):
    """
    Folder Comparison & Synchronization Workspace.
    """

    def __init__(self, parent: ttk.Widget):
        super().__init__(parent)
        self.worker = AsyncWorker(self)

        self.folder_a_var = tk.StringVar(value=os.getcwd())
        self.folder_b_var = tk.StringVar()
        self.use_hash_var = tk.BooleanVar(value=False)
        self.filter_var = tk.StringVar(value="All Items")
        self.status_var = tk.StringVar(value="Select Folder A and Folder B, then click 'Compare Folders'.")

        self.kpi_ident_var = tk.StringVar(value="0")
        self.kpi_mod_var = tk.StringVar(value="0")
        self.kpi_only_a_var = tk.StringVar(value="0")
        self.kpi_only_b_var = tk.StringVar(value="0")

        self.current_report: Optional[FolderComparisonReport] = None

        self._build_ui()

    def _build_ui(self):
        container = ttk.Frame(self, padding=16)
        container.pack(fill="both", expand=True)

        # 1. Header
        header = ttk.Frame(container)
        header.pack(fill="x", pady=(0, 12))
        ttk.Label(header, text="Folder Comparison & Safe Sync", style="PageTitle.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Identify structural diffs, missing files, and modified timestamps between directories",
            style="PageSubtitle.TLabel"
        ).pack(anchor="w", pady=(2, 0))

        # 2. Controls Card
        card = ttk.LabelFrame(container, text="Comparison Paths & Parameters", style="Card.TLabelframe", padding=12)
        card.pack(fill="x", pady=(0, 10))

        # Row 1: Folder A
        r1 = ttk.Frame(card, style="Surface.TFrame")
        r1.pack(fill="x", pady=(0, 6))
        ttk.Label(r1, text="Folder A (Base):", style="CardTitle.TLabel", width=16).pack(side="left")
        ttk.Entry(r1, textvariable=self.folder_a_var, font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(r1, text="Browse A...", command=lambda: self._browse("A")).pack(side="left")

        # Row 2: Folder B
        r2 = ttk.Frame(card, style="Surface.TFrame")
        r2.pack(fill="x", pady=(0, 8))
        ttk.Label(r2, text="Folder B (Target):", style="CardTitle.TLabel", width=16).pack(side="left")
        ttk.Entry(r2, textvariable=self.folder_b_var, font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(r2, text="Browse B...", command=lambda: self._browse("B")).pack(side="left")

        # Row 3: Action Buttons & Options
        r3 = ttk.Frame(card, style="Surface.TFrame")
        r3.pack(fill="x")

        ttk.Checkbutton(r3, text="Verify File Hashes (Thorough SHA-256)", variable=self.use_hash_var).pack(side="left", padx=(0, 16))

        self.btn_compare = ttk.Button(r3, text="⚖️ Compare Folders", style="Primary.TButton", command=self._start_compare)
        self.btn_compare.pack(side="left", padx=(0, 8))

        self.btn_sync_a_to_b = ttk.Button(
            r3, text="➡ Sync Missing A -> B", command=self._sync_a_to_b, state="disabled"
        )
        self.btn_sync_a_to_b.pack(side="left", padx=(0, 16))

        ttk.Label(r3, text="View Filter:").pack(side="left", padx=(10, 4))
        filter_combo = ttk.Combobox(
            r3,
            textvariable=self.filter_var,
            values=["All Items", "Differences Only", "Only in A", "Only in B", "Modified", "Identical"],
            state="readonly",
            width=16
        )
        filter_combo.pack(side="left")
        filter_combo.bind("<<ComboboxSelected>>", lambda e: self._apply_filter())

        # 3. Progress Bar & Status
        self.progress_bar = ttk.Progressbar(container, mode="indeterminate")
        self.progress_bar.pack(fill="x", pady=(0, 4))
        self.lbl_status = ttk.Label(container, textvariable=self.status_var, style="PageSubtitle.TLabel")
        self.lbl_status.pack(anchor="w", pady=(0, 8))

        # 4. KPI Summary Cards
        kpi_row = ttk.Frame(container)
        kpi_row.pack(fill="x", pady=(0, 10))
        for i in range(4):
            kpi_row.columnconfigure(i, weight=1)

        self._build_kpi_card(kpi_row, 0, "IDENTICAL FILES", self.kpi_ident_var)
        self._build_kpi_card(kpi_row, 1, "MODIFIED FILES", self.kpi_mod_var)
        self._build_kpi_card(kpi_row, 2, "ONLY IN FOLDER A", self.kpi_only_a_var)
        self._build_kpi_card(kpi_row, 3, "ONLY IN FOLDER B", self.kpi_only_b_var)

        # 5. Diff Table
        tbl_card = ttk.LabelFrame(container, text="Folder Comparison Differences", style="Card.TLabelframe", padding=10)
        tbl_card.pack(fill="both", expand=True)

        cols = ("path", "status", "size_a", "size_b")
        self.table = ttk.Treeview(tbl_card, columns=cols, show="headings", height=12)
        self.table.heading("path", text="Relative File Path")
        self.table.heading("status", text="Comparison Status")
        self.table.heading("size_a", text="Size in A")
        self.table.heading("size_b", text="Size in B")

        self.table.column("path", width=520, anchor="w")
        self.table.column("status", width=180, anchor="w")
        self.table.column("size_a", width=120, anchor="e")
        self.table.column("size_b", width=120, anchor="e")

        vsb = ttk.Scrollbar(tbl_card, orient="vertical", command=self.table.yview)
        hsb = ttk.Scrollbar(tbl_card, orient="horizontal", command=self.table.xview)
        self.table.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.table.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        tbl_card.rowconfigure(0, weight=1)
        tbl_card.columnconfigure(0, weight=1)

    def _build_kpi_card(self, parent: ttk.Widget, col: int, title: str, var: tk.StringVar):
        card = ttk.LabelFrame(parent, text=title, style="Card.TLabelframe", padding=8)
        card.grid(row=0, column=col, padx=4, sticky="nsew")
        lbl = ttk.Label(card, textvariable=var, style="KpiValue.TLabel", anchor="center")
        lbl.pack(fill="both", expand=True)

    def _browse(self, target: str):
        curr = self.folder_a_var.get() if target == "A" else self.folder_b_var.get()
        selected = filedialog.askdirectory(initialdir=curr or os.getcwd())
        if selected:
            if target == "A":
                self.folder_a_var.set(selected)
            else:
                self.folder_b_var.set(selected)

    def _start_compare(self):
        fa = self.folder_a_var.get().strip()
        fb = self.folder_b_var.get().strip()

        if not fa or not Path(fa).is_dir():
            messagebox.showerror("Invalid Folder A", "Please select a valid directory for Folder A.")
            return
        if not fb or not Path(fb).is_dir():
            messagebox.showerror("Invalid Folder B", "Please select a valid directory for Folder B.")
            return
        if Path(fa).resolve() == Path(fb).resolve():
            messagebox.showwarning("Same Folders", "Folder A and Folder B point to the exact same path.")
            return

        use_hash = self.use_hash_var.get()
        self.btn_compare.config(state="disabled")
        self.btn_sync_a_to_b.config(state="disabled")
        self.progress_bar.start(10)
        self.status_var.set("Comparing folders in background...")

        def _task(cancel_event, queue):
            return FolderComparer.compare(fa, fb, use_hash=use_hash)

        self.worker.start(
            target=_task,
            on_complete=self._on_compare_complete,
            on_error=self._on_compare_error,
            thread_name="OrganixCompareWorker"
        )

    def _on_compare_complete(self, report: FolderComparisonReport):
        self.progress_bar.stop()
        self.btn_compare.config(state="normal")
        self.current_report = report

        self.kpi_ident_var.set(f"{report.identical_count:,}")
        self.kpi_mod_var.set(f"{report.modified_count:,}")
        self.kpi_only_a_var.set(f"{report.only_in_a_count:,}")
        self.kpi_only_b_var.set(f"{report.only_in_b_count:,}")

        self.status_var.set(
            f"Comparison complete in {report.elapsed_seconds}s. "
            f"Identical: {report.identical_count}, Modified: {report.modified_count}, "
            f"Only in A: {report.only_in_a_count}, Only in B: {report.only_in_b_count}."
        )

        self.btn_sync_a_to_b.config(state="normal" if report.only_in_a_count > 0 else "disabled")
        self._apply_filter()

    def _on_compare_error(self, err_msg: str):
        self.progress_bar.stop()
        self.btn_compare.config(state="normal")
        self.status_var.set(f"Comparison error: {err_msg}")
        messagebox.showerror("Comparison Error", err_msg)

    def _apply_filter(self):
        if not self.current_report:
            return

        for item in self.table.get_children():
            self.table.delete(item)

        flt = self.filter_var.get()
        rows = []
        for diff in self.current_report.items:
            if flt == "Differences Only" and diff.status == ComparisonStatus.IDENTICAL:
                continue
            elif flt == "Only in A" and diff.status != ComparisonStatus.ONLY_IN_A:
                continue
            elif flt == "Only in B" and diff.status != ComparisonStatus.ONLY_IN_B:
                continue
            elif flt == "Modified" and diff.status != ComparisonStatus.MODIFIED:
                continue
            elif flt == "Identical" and diff.status != ComparisonStatus.IDENTICAL:
                continue

            status_label = {
                ComparisonStatus.IDENTICAL: "✔ Identical",
                ComparisonStatus.MODIFIED: "⚠️ Modified",
                ComparisonStatus.ONLY_IN_A: "⬅ Only in Folder A",
                ComparisonStatus.ONLY_IN_B: "➡ Only in Folder B",
            }.get(diff.status, str(diff.status))

            rows.append((diff.relative_path, status_label, format_size(diff.size_a), format_size(diff.size_b)))

        chunked_tree_insert(self.table, rows, chunk_size=50)

    def _sync_a_to_b(self):
        if not self.current_report or self.current_report.only_in_a_count == 0:
            return

        count = self.current_report.only_in_a_count
        confirm = messagebox.askyesno(
            "Confirm Safe Synchronization",
            f"Copy {count} missing file(s) from Folder A into Folder B?\n\n"
            "Safety: Existing files in Folder B will never be overwritten.",
        )
        if not confirm:
            return

        report = self.current_report
        self.btn_sync_a_to_b.config(state="disabled")
        self.progress_bar.start(10)
        self.status_var.set(f"Syncing {count} files in background...")

        def _sync_task(cancel_event, queue):
            return FolderComparer.safe_sync_missing_to_target(report)

        self.worker.start(
            target=_sync_task,
            on_complete=self._on_sync_complete,
            on_error=self._on_compare_error,
            thread_name="OrganixSyncWorker"
        )

    def _on_sync_complete(self, res):
        self.progress_bar.stop()
        copied, failed, errors = res
        msg = f"Synchronized {copied} file(s) into Folder B."
        if failed > 0:
            msg += f" ({failed} errors)"
            messagebox.showwarning("Sync Completed with Issues", msg + "\n\n" + "\n".join(errors[:10]))
        else:
            messagebox.showinfo("Sync Complete", msg)

        self._start_compare()
