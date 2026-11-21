"""
Folder Comparison View Panel.
"""

from __future__ import annotations

import os
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from organix.modules.compare.service import ComparisonStatus, FolderComparer, FolderComparisonReport


class CompareView(ttk.Frame):
    """
    Folder Comparison View Panel.
    Allows comparing two directory trees, viewing file discrepancies,
    and safely synchronizing missing files with collision protection.
    """

    def __init__(self, parent: ttk.Widget):
        super().__init__(parent)
        self.folder_a_var = tk.StringVar(value=os.getcwd())
        self.folder_b_var = tk.StringVar()
        self.use_hash_var = tk.BooleanVar(value=False)
        self.filter_var = tk.StringVar(value="All")
        self.status_var = tk.StringVar(value="Select Folder A and Folder B, then click 'Compare Folders'.")

        self.kpi_ident_var = tk.StringVar(value="—")
        self.kpi_mod_var = tk.StringVar(value="—")
        self.kpi_only_a_var = tk.StringVar(value="—")
        self.kpi_only_b_var = tk.StringVar(value="—")

        self.current_report: Optional[FolderComparisonReport] = None

        self._build_ui()

    def _build_ui(self):
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill="both", expand=True)

        # 1. Header
        ttk.Label(
            outer,
            text="Folder Comparison — Two-Way Directory Diff & Safe Sync",
            font=("Segoe UI", 14, "bold"),
            foreground="#1A237E"
        ).pack(anchor="w", pady=(0, 6))

        # 2. Path Selectors
        paths_frame = ttk.LabelFrame(outer, text="Folders to Compare", padding=10)
        paths_frame.pack(fill="x", pady=4)

        # Folder A
        row_a = ttk.Frame(paths_frame)
        row_a.pack(fill="x", pady=2)
        ttk.Label(row_a, text="Folder A:", width=10).pack(side="left")
        ttk.Entry(row_a, textvariable=self.folder_a_var).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(row_a, text="Browse A...", command=lambda: self._browse("A")).pack(side="left")

        # Folder B
        row_b = ttk.Frame(paths_frame)
        row_b.pack(fill="x", pady=2)
        ttk.Label(row_b, text="Folder B:", width=10).pack(side="left")
        ttk.Entry(row_b, textvariable=self.folder_b_var).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(row_b, text="Browse B...", command=lambda: self._browse("B")).pack(side="left")

        # Options & Compare Action
        opt_row = ttk.Frame(paths_frame)
        opt_row.pack(fill="x", pady=(6, 0))
        ttk.Checkbutton(opt_row, text="Verify Content with SHA-256 Hashes (Slower but 100% Exact)", variable=self.use_hash_var).pack(side="left")

        self.btn_compare = ttk.Button(opt_row, text="▶ Compare Folders", command=self._start_compare)
        self.btn_compare.pack(side="right", padx=(0, 4))

        # 3. KPI Summary
        kpi_frame = ttk.Frame(outer, padding=(0, 6))
        kpi_frame.pack(fill="x")
        for i in range(4):
            kpi_frame.columnconfigure(i, weight=1)

        self._create_kpi_card(kpi_frame, 0, "Identical Files", self.kpi_ident_var)
        self._create_kpi_card(kpi_frame, 1, "Modified Files", self.kpi_mod_var)
        self._create_kpi_card(kpi_frame, 2, "Only in Folder A", self.kpi_only_a_var)
        self._create_kpi_card(kpi_frame, 3, "Only in Folder B", self.kpi_only_b_var)

        # 4. Filter Toolbar & Actions
        filter_bar = ttk.Frame(outer)
        filter_bar.pack(fill="x", pady=4)

        ttk.Label(filter_bar, text="Filter:").pack(side="left", padx=(0, 6))
        for flt in ("All", "Differences Only", "Only in A", "Only in B", "Modified", "Identical"):
            ttk.Radiobutton(
                filter_bar, text=flt, value=flt,
                variable=self.filter_var,
                command=self._apply_filter
            ).pack(side="left", padx=4)

        self.btn_sync_a_to_b = ttk.Button(
            filter_bar, text="Copy A's Missing Files to B",
            command=lambda: self._sync_missing("A_TO_B"), state="disabled"
        )
        self.btn_sync_a_to_b.pack(side="right", padx=4)

        # 5. Table
        table_frame = ttk.Frame(outer)
        table_frame.pack(fill="both", expand=True, pady=4)

        cols = ("path", "status", "size_a", "size_b")
        self.table = ttk.Treeview(table_frame, columns=cols, show="headings", height=12)
        self.table.heading("path", text="Relative File Path")
        self.table.heading("status", text="Comparison Status")
        self.table.heading("size_a", text="Size in A")
        self.table.heading("size_b", text="Size in B")

        self.table.column("path", width=500, anchor="w")
        self.table.column("status", width=180, anchor="w")
        self.table.column("size_a", width=120, anchor="e")
        self.table.column("size_b", width=120, anchor="e")

        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.table.yview)
        hsb = ttk.Scrollbar(table_frame, orient="horizontal", command=self.table.xview)
        self.table.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.table.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        # 6. Status Label
        ttk.Label(outer, textvariable=self.status_var, font=("Segoe UI", 9)).pack(anchor="w", pady=(4, 0))

    def _create_kpi_card(self, parent: ttk.Widget, col: int, title: str, var: tk.StringVar):
        card = ttk.LabelFrame(parent, text=title, padding=6)
        card.grid(row=0, column=col, padx=3, sticky="nsew")
        lbl = ttk.Label(card, textvariable=var, font=("Segoe UI", 12, "bold"), anchor="center")
        lbl.pack(fill="both", expand=True)

    def _browse(self, target: str):
        current = self.folder_a_var.get() if target == "A" else self.folder_b_var.get()
        selected = filedialog.askdirectory(initialdir=current or os.getcwd())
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

        self.status_var.set("Comparing folders...")
        self.btn_compare.config(state="disabled")
        self.update_idletasks()

        try:
            report = FolderComparer.compare(fa, fb, use_hash=self.use_hash_var.get())
            self.current_report = report
            self._render_report(report)
        except Exception as exc:
            messagebox.showerror("Comparison Error", str(exc))
            self.status_var.set(f"Error: {exc}")
        finally:
            self.btn_compare.config(state="normal")

    def _render_report(self, report: FolderComparisonReport):
        self.kpi_ident_var.set(f"{report.identical_count:,}")
        self.kpi_mod_var.set(f"{report.modified_count:,}")
        self.kpi_only_a_var.set(f"{report.only_in_a_count:,}")
        self.kpi_only_b_var.set(f"{report.only_in_b_count:,}")

        self.status_var.set(
            f"Comparison complete in {report.elapsed_seconds}s. "
            f"Found {report.identical_count} identical, {report.modified_count} modified, "
            f"{report.only_in_a_count} only in A, {report.only_in_b_count} only in B."
        )

        self.btn_sync_a_to_b.config(state="normal" if report.only_in_a_count > 0 else "disabled")
        self._apply_filter()

    def _apply_filter(self):
        if not self.current_report:
            return

        for item in self.table.get_children():
            self.table.delete(item)

        flt = self.filter_var.get()
        for diff in self.current_report.items:
            # Check filter criteria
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

            self.table.insert(
                "", "end",
                values=(str(diff.relative_path), status_label, diff.formatted_size_a, diff.formatted_size_b)
            )

    def _sync_missing(self, direction: str):
        if not self.current_report:
            return

        missing_in_b = [d for d in self.current_report.items if d.status == ComparisonStatus.ONLY_IN_A]
        if not missing_in_b:
            messagebox.showinfo("Nothing to Sync", "No files are missing in Folder B.")
            return

        confirm = messagebox.askyesno(
            "Confirm Synchronization",
            f"Copy {len(missing_in_b)} missing file(s) from Folder A into Folder B?\n\n"
            f"Destination: {self.current_report.folder_b}\n\n"
            "Existing files will not be overwritten (unique naming applied if necessary).\n"
            "This operation will be logged to History and can be undone."
        )
        if not confirm:
            return

        copied = FolderComparer.sync_missing_files(
            source_root=self.current_report.folder_a,
            dest_root=self.current_report.folder_b,
            items_to_copy=missing_in_b,
        )

        messagebox.showinfo("Sync Complete", f"Successfully copied {copied} file(s) into Folder B.")
        self._start_compare()  # Re-run comparison
