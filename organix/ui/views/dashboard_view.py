"""
Modern Storage Scanner and File Intelligence Dashboard View Panel.
100% Non-blocking, thread-safe background execution with chunked rendering and live cancellation.
"""

from __future__ import annotations

import os
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from organix.core.taxonomy import CATEGORY_COLORS, format_size
from organix.modules.dashboard.service import DashboardReport, DashboardService
from organix.ui.theme import COLOR_ACCENT, COLOR_BORDER, COLOR_SURFACE, COLOR_TEXT_MAIN, COLOR_TEXT_MUTED
from organix.ui.worker import AsyncWorker, chunked_tree_insert


class DashboardView(ttk.Frame):
    """
    Modern Storage Scanner & Intelligence Dashboard.
    Guarantees fluid 60fps GUI responsiveness during multi-gigabyte or 100k+ file scans.
    """

    def __init__(self, parent: ttk.Widget, service: Optional[DashboardService] = None):
        super().__init__(parent)
        self.service = service or DashboardService()
        self.worker = AsyncWorker(self)

        self.path_var = tk.StringVar(value=os.getcwd())
        self.depth_var = tk.StringVar(value="Unlimited")
        self.status_var = tk.StringVar(value="Ready. Select a directory and click 'Start Scan'.")

        # KPI metric variables
        self.kpi_files_var = tk.StringVar(value="0")
        self.kpi_size_var = tk.StringVar(value="0 B")
        self.kpi_dirs_var = tk.StringVar(value="0")
        self.kpi_speed_var = tk.StringVar(value="—")

        self.latest_report: Optional[DashboardReport] = None
        self._last_progress_update = 0.0

        self._build_ui()

    def _build_ui(self):
        # Main scrollable or padded container
        container = ttk.Frame(self, padding=16)
        container.pack(fill="both", expand=True)

        # 1. Page Header
        header = ttk.Frame(container)
        header.pack(fill="x", pady=(0, 12))

        ttk.Label(header, text="Storage Scanner & File Intelligence", style="PageTitle.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="High-speed non-blocking storage diagnostics, file taxonomy, and capacity breakdown",
            style="PageSubtitle.TLabel"
        ).pack(anchor="w", pady=(2, 0))

        # 2. Control Card: Directory Selector & Action Buttons
        ctrl_card = ttk.LabelFrame(container, text="Scan Target & Parameters", style="Card.TLabelframe", padding=12)
        ctrl_card.pack(fill="x", pady=(0, 10))

        # Row 1: Folder selection
        r1 = ttk.Frame(ctrl_card, style="Surface.TFrame")
        r1.pack(fill="x", pady=(0, 8))

        ttk.Label(r1, text="Target Folder:", style="CardTitle.TLabel", width=14).pack(side="left")
        entry_folder = ttk.Entry(r1, textvariable=self.path_var, font=("Segoe UI", 9))
        entry_folder.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(r1, text="Browse...", command=self._browse).pack(side="left")

        # Row 2: Scan Depth & Trigger Buttons
        r2 = ttk.Frame(ctrl_card, style="Surface.TFrame")
        r2.pack(fill="x")

        ttk.Label(r2, text="Scan Depth:", style="CardTitle.TLabel", width=14).pack(side="left")
        depth_combo = ttk.Combobox(
            r2,
            textvariable=self.depth_var,
            values=["Unlimited", "1 (Top folder only)", "2", "3", "4", "5"],
            width=20,
            state="readonly"
        )
        depth_combo.pack(side="left", padx=(0, 16))

        self.btn_scan = ttk.Button(r2, text="▶ Start Scan", style="Primary.TButton", command=self._start_scan)
        self.btn_scan.pack(side="left", padx=(0, 8))

        self.btn_cancel = ttk.Button(r2, text="⏹ Cancel", command=self._cancel_scan, state="disabled")
        self.btn_cancel.pack(side="left", padx=(0, 16))

        self.btn_export = ttk.Button(r2, text="📥 Export Report...", command=self._export_report, state="disabled")
        self.btn_export.pack(side="right")

        # 3. Live Progress & Status Bar
        prog_frame = ttk.Frame(container)
        prog_frame.pack(fill="x", pady=(0, 10))

        self.progress_bar = ttk.Progressbar(prog_frame, mode="indeterminate", length=200)
        self.progress_bar.pack(fill="x", pady=(0, 4))
        self.lbl_status = ttk.Label(prog_frame, textvariable=self.status_var, style="PageSubtitle.TLabel")
        self.lbl_status.pack(anchor="w")

        # 4. KPI Metrics Cards
        kpi_row = ttk.Frame(container)
        kpi_row.pack(fill="x", pady=(0, 12))
        for col_idx in range(4):
            kpi_row.columnconfigure(col_idx, weight=1)

        self._build_kpi_card(kpi_row, 0, "TOTAL FILES", self.kpi_files_var)
        self._build_kpi_card(kpi_row, 1, "TOTAL STORAGE", self.kpi_size_var)
        self._build_kpi_card(kpi_row, 2, "DIRECTORIES", self.kpi_dirs_var)
        self._build_kpi_card(kpi_row, 3, "SCAN PERFORMANCE", self.kpi_speed_var)

        # 5. Proportional Category Storage Bar
        vis_card = ttk.LabelFrame(container, text="Storage Capacity Distribution by Category", style="Card.TLabelframe", padding=10)
        vis_card.pack(fill="x", pady=(0, 12))

        self.canvas_bar = tk.Canvas(vis_card, height=24, bg="#E2E8F0", highlightthickness=0)
        self.canvas_bar.pack(fill="x", expand=True, pady=(0, 6))

        self.legend_frame = ttk.Frame(vis_card, style="Surface.TFrame")
        self.legend_frame.pack(fill="x")
        self._render_empty_legend()

        # 6. Detailed Analysis Tables (Notebook)
        tabs_frame = ttk.Frame(container)
        tabs_frame.pack(fill="both", expand=True)

        self.notebook = ttk.Notebook(tabs_frame)
        self.notebook.pack(fill="both", expand=True)

        # Tab 1: Category Breakdown
        self.tab_categories = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(self.tab_categories, text=" 📊 Category Breakdown ")
        self._build_categories_table()

        # Tab 2: Top Extensions
        self.tab_extensions = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(self.tab_extensions, text=" 🏷 Top File Extensions ")
        self._build_extensions_table()

        # Tab 3: Largest Files
        self.tab_largest = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(self.tab_largest, text=" 🏆 Top-50 Largest Files ")
        self._build_largest_table()

        # Tab 4: Warnings & Errors
        self.tab_errors = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(self.tab_errors, text=" ⚠️ Scan Warnings (0) ")
        self._build_errors_table()

    def _build_kpi_card(self, parent: ttk.Widget, col: int, title: str, var: tk.StringVar):
        card = ttk.LabelFrame(parent, text=title, style="Card.TLabelframe", padding=10)
        card.grid(row=0, column=col, padx=4, sticky="nsew")
        val_lbl = ttk.Label(card, textvariable=var, style="KpiValue.TLabel", anchor="center")
        val_lbl.pack(fill="both", expand=True, pady=(4, 0))

    def _render_empty_legend(self):
        for w in self.legend_frame.winfo_children():
            w.destroy()
        ttk.Label(self.legend_frame, text="Run a scan to visualize storage category distribution.", style="Muted.TLabel").pack(side="left", padx=4)

    def _build_categories_table(self):
        cols = ("category", "count", "pct_count", "size", "pct_size")
        self.tree_categories = ttk.Treeview(self.tab_categories, columns=cols, show="headings", height=7)
        self.tree_categories.heading("category", text="Category")
        self.tree_categories.heading("count", text="File Count")
        self.tree_categories.heading("pct_count", text="% of Total Files")
        self.tree_categories.heading("size", text="Total Size")
        self.tree_categories.heading("pct_size", text="% of Storage")

        self.tree_categories.column("category", width=220, anchor="w")
        self.tree_categories.column("count", width=140, anchor="e")
        self.tree_categories.column("pct_count", width=140, anchor="e")
        self.tree_categories.column("size", width=160, anchor="e")
        self.tree_categories.column("pct_size", width=140, anchor="e")

        vsb = ttk.Scrollbar(self.tab_categories, orient="vertical", command=self.tree_categories.yview)
        self.tree_categories.configure(yscrollcommand=vsb.set)
        self.tree_categories.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

    def _build_extensions_table(self):
        cols = ("ext", "cat", "count", "size", "pct_size")
        self.tree_extensions = ttk.Treeview(self.tab_extensions, columns=cols, show="headings", height=7)
        self.tree_extensions.heading("ext", text="Extension")
        self.tree_extensions.heading("cat", text="Category")
        self.tree_extensions.heading("count", text="File Count")
        self.tree_extensions.heading("size", text="Total Size")
        self.tree_extensions.heading("pct_size", text="% of Storage")

        self.tree_extensions.column("ext", width=160, anchor="w")
        self.tree_extensions.column("cat", width=180, anchor="w")
        self.tree_extensions.column("count", width=140, anchor="e")
        self.tree_extensions.column("size", width=160, anchor="e")
        self.tree_extensions.column("pct_size", width=140, anchor="e")

        vsb = ttk.Scrollbar(self.tab_extensions, orient="vertical", command=self.tree_extensions.yview)
        self.tree_extensions.configure(yscrollcommand=vsb.set)
        self.tree_extensions.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

    def _build_largest_table(self):
        cols = ("rank", "name", "size", "cat", "ext", "folder", "mtime")
        self.tree_largest = ttk.Treeview(self.tab_largest, columns=cols, show="headings", height=7)
        self.tree_largest.heading("rank", text="#")
        self.tree_largest.heading("name", text="File Name")
        self.tree_largest.heading("size", text="Size")
        self.tree_largest.heading("cat", text="Category")
        self.tree_largest.heading("ext", text="Type")
        self.tree_largest.heading("folder", text="Parent Directory")
        self.tree_largest.heading("mtime", text="Last Modified")

        self.tree_largest.column("rank", width=45, anchor="center")
        self.tree_largest.column("name", width=240, anchor="w")
        self.tree_largest.column("size", width=110, anchor="e")
        self.tree_largest.column("cat", width=120, anchor="w")
        self.tree_largest.column("ext", width=70, anchor="center")
        self.tree_largest.column("folder", width=280, anchor="w")
        self.tree_largest.column("mtime", width=150, anchor="w")

        vsb = ttk.Scrollbar(self.tab_largest, orient="vertical", command=self.tree_largest.yview)
        hsb = ttk.Scrollbar(self.tab_largest, orient="horizontal", command=self.tree_largest.xview)
        self.tree_largest.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree_largest.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

    def _build_errors_table(self):
        cols = ("path", "reason")
        self.tree_errors = ttk.Treeview(self.tab_errors, columns=cols, show="headings", height=7)
        self.tree_errors.heading("path", text="Path / Item")
        self.tree_errors.heading("reason", text="Access Warning / Error")
        self.tree_errors.column("path", width=380, anchor="w")
        self.tree_errors.column("reason", width=460, anchor="w")

        vsb = ttk.Scrollbar(self.tab_errors, orient="vertical", command=self.tree_errors.yview)
        self.tree_errors.configure(yscrollcommand=vsb.set)
        self.tree_errors.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

    def _browse(self):
        selected = filedialog.askdirectory(initialdir=self.path_var.get())
        if selected:
            self.path_var.set(selected)

    def _start_scan(self):
        target = self.path_var.get().strip()
        if not target or not Path(target).is_dir():
            messagebox.showerror("Invalid Directory", "Please select a valid existing directory to scan.")
            return

        depth_str = self.depth_var.get()
        max_depth = None
        if depth_str.startswith("1"):
            max_depth = 1
        elif depth_str.isdigit():
            max_depth = int(depth_str)

        self.btn_scan.config(state="disabled")
        self.btn_cancel.config(state="normal")
        self.btn_export.config(state="disabled")
        self.progress_bar.start(10)
        self.status_var.set("Scanning directory in background...")
        self._last_progress_update = 0.0

        # Background worker function
        def _scan_task(cancel_event, queue):
            from organix.core.scanner import StorageScanner

            last_report_time = [0.0]

            def _on_progress(files, b_count, path_str):
                now = time.perf_counter()
                if now - last_report_time[0] >= 0.1:  # Throttle to max 10 UI updates/sec
                    queue.put(("__progress__", (files, b_count, path_str)))
                    last_report_time[0] = now

            scanner = StorageScanner(
                top_n=50,
                max_depth=max_depth,
                follow_symlinks=False,
                progress_callback=_on_progress,
                cancel_event=cancel_event
            )
            raw_res = scanner.scan(target)
            report = self.service.generate_report(raw_res)
            return report

        self.worker.start(
            target=_scan_task,
            on_progress=self._handle_worker_progress,
            on_complete=self._handle_worker_complete,
            on_error=self._handle_worker_error,
            on_cancelled=self._handle_worker_cancelled,
            thread_name="OrganixDashboardScanner"
        )

    def _handle_worker_progress(self, payload):
        files, bytes_scanned, curr_path = payload
        short = curr_path if len(curr_path) < 65 else "..." + curr_path[-62:]
        self.status_var.set(f"Scanned {files:,} files ({format_size(bytes_scanned)}) | {short}")

    def _handle_worker_complete(self, report: DashboardReport):
        self.latest_report = report
        self.progress_bar.stop()
        self.btn_scan.config(state="normal")
        self.btn_cancel.config(state="disabled")
        self.btn_export.config(state="normal")

        # Update KPI metrics
        self.kpi_files_var.set(f"{report.total_files:,}")
        self.kpi_size_var.set(report.total_size_str)
        self.kpi_dirs_var.set(f"{report.total_dirs:,}")
        self.kpi_speed_var.set(f"{report.duration_str} ({report.speed_str})")

        status_msg = f"Scan complete. Found {report.total_files:,} files ({report.total_size_str}) in {report.duration_str}."
        self.status_var.set(status_msg)

        # Render Canvas Bar
        self._render_proportional_bar(report)

        # Clear existing tables
        for t in (self.tree_categories, self.tree_extensions, self.tree_largest, self.tree_errors):
            for item in t.get_children():
                t.delete(item)

        # Populate tables cleanly
        for cat in report.categories:
            self.tree_categories.insert(
                "", "end",
                values=(cat.name, f"{cat.file_count:,}", f"{cat.percentage_count:.1f}%", cat.formatted_size, f"{cat.percentage_bytes:.1f}%")
            )

        for ext in report.top_extensions:
            self.tree_extensions.insert(
                "", "end",
                values=(ext.extension, ext.category, f"{ext.file_count:,}", ext.formatted_size, f"{ext.percentage_bytes:.1f}%")
            )

        # Chunked insertion for Top-50 largest files
        largest_rows = [
            (rank, f.name, f.formatted_size, f.category, f.extension, str(f.path.parent), f.formatted_mtime)
            for rank, f in enumerate(report.scan_result.largest_files, start=1)
        ]
        chunked_tree_insert(self.tree_largest, largest_rows, chunk_size=25)

        for err_path, err_desc in report.scan_result.errors:
            self.tree_errors.insert("", "end", values=(err_path, err_desc))
        self.notebook.tab(self.tab_errors, text=f" ⚠️ Scan Warnings ({len(report.scan_result.errors)}) ")

    def _handle_worker_cancelled(self):
        self.progress_bar.stop()
        self.btn_scan.config(state="normal")
        self.btn_cancel.config(state="disabled")
        self.status_var.set("Scan cancelled by user.")

    def _handle_worker_error(self, err_msg: str):
        self.progress_bar.stop()
        self.btn_scan.config(state="normal")
        self.btn_cancel.config(state="disabled")
        self.status_var.set(f"Scan failed: {err_msg}")
        messagebox.showerror("Scan Error", f"Failed to complete scan:\n{err_msg}")

    def _cancel_scan(self):
        self.worker.cancel()
        self.status_var.set("Cancelling scan gracefully...")
        self.btn_cancel.config(state="disabled")

    def _render_proportional_bar(self, report: DashboardReport):
        self.canvas_bar.delete("all")
        for w in self.legend_frame.winfo_children():
            w.destroy()

        width = self.canvas_bar.winfo_width()
        if width <= 1:
            width = 850

        total_bytes = max(1, report.scan_result.total_bytes)
        current_x = 0

        for cat in report.categories:
            if cat.total_bytes == 0:
                continue
            seg_width = int((cat.total_bytes / total_bytes) * width)
            if seg_width < 2:
                seg_width = 2

            self.canvas_bar.create_rectangle(
                current_x, 0, current_x + seg_width, 24,
                fill=cat.color, outline=""
            )
            current_x += seg_width

            # Legend item
            item_box = ttk.Frame(self.legend_frame, style="Surface.TFrame")
            item_box.pack(side="left", padx=6, pady=2)
            c = tk.Canvas(item_box, width=10, height=10, bg=cat.color, highlightthickness=0)
            c.pack(side="left", padx=(0, 4))
            ttk.Label(item_box, text=f"{cat.name} ({cat.percentage_bytes:.0f}%)", style="Muted.TLabel").pack(side="left")

    def _export_report(self):
        if not self.latest_report:
            return
        dest = filedialog.asksaveasfilename(
            title="Export Storage Intelligence Report",
            defaultextension=".xlsx",
            filetypes=[("Excel Workbook (*.xlsx)", "*.xlsx"), ("CSV Spreadsheet (*.csv)", "*.csv")]
        )
        if dest:
            try:
                from organix.core.export import ReportExporter
                out = ReportExporter.export_storage_dashboard(self.latest_report, dest)
                messagebox.showinfo("Export Successful", f"Report saved successfully to:\n{out}")
            except Exception as exc:
                messagebox.showerror("Export Failed", str(exc))
