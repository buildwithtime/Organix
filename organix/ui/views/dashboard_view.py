"""
Storage Scanner and File Intelligence Dashboard View Panel.
"""

from __future__ import annotations

import os
import queue
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from organix.core.taxonomy import CATEGORY_COLORS, format_size
from organix.modules.dashboard.service import DashboardReport, DashboardService


class DashboardView(ttk.Frame):
    """
    Dashboard View Panel featuring:
    - Path selection and scan configuration.
    - Non-blocking execution with live cancellation and progress updates.
    - Proportional multi-category canvas visualization.
    - Tabulated breakdown for Categories, Top Extensions, and Largest Files.
    - Permission error / scan issues ledger.
    """

    def __init__(self, parent: ttk.Widget, service: Optional[DashboardService] = None):
        super().__init__(parent)
        self.service = service or DashboardService()
        self.msg_queue: queue.Queue = queue.Queue()

        self.path_var = tk.StringVar(value=os.getcwd())
        self.depth_var = tk.StringVar(value="Unlimited")
        self.status_var = tk.StringVar(value="Ready. Select a directory and click 'Start Scan'.")
        self.kpi_files_var = tk.StringVar(value="—")
        self.kpi_size_var = tk.StringVar(value="—")
        self.kpi_dirs_var = tk.StringVar(value="—")
        self.kpi_speed_var = tk.StringVar(value="—")

        self.latest_report: Optional[DashboardReport] = None

        self._build_ui()
        self._poll_queue()

    def _build_ui(self):
        # 1. Top Controls Bar
        control_frame = ttk.LabelFrame(self, text="Target Directory & Options", padding=10)
        control_frame.pack(fill="x", padx=10, pady=(10, 5))

        # Row 1: Path & Browse
        row1 = ttk.Frame(control_frame)
        row1.pack(fill="x", pady=(0, 6))
        ttk.Label(row1, text="Folder:", width=8).pack(side="left")
        ttk.Entry(row1, textvariable=self.path_var).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(row1, text="Browse...", command=self._browse).pack(side="left")

        # Row 2: Options & Action Buttons
        row2 = ttk.Frame(control_frame)
        row2.pack(fill="x")
        ttk.Label(row2, text="Max Depth:", width=10).pack(side="left")
        depth_combo = ttk.Combobox(
            row2, textvariable=self.depth_var,
            values=["Unlimited", "1 (Top folder only)", "2", "3", "4", "5"],
            width=18, state="readonly"
        )
        depth_combo.pack(side="left", padx=(0, 15))

        self.btn_scan = ttk.Button(row2, text="▶ Start Scan", command=self._start_scan)
        self.btn_scan.pack(side="left", padx=(0, 8))

        self.btn_cancel = ttk.Button(row2, text="⏹ Cancel", command=self._cancel_scan, state="disabled")
        self.btn_cancel.pack(side="left", padx=(0, 15))

        self.btn_export = ttk.Button(row2, text="📥 Export Report...", command=self._export_report, state="disabled")
        self.btn_export.pack(side="right")

        # 2. Progress Indicator
        prog_frame = ttk.Frame(self, padding=(10, 4))
        prog_frame.pack(fill="x")
        self.progress_bar = ttk.Progressbar(prog_frame, mode="indeterminate")
        self.progress_bar.pack(fill="x", pady=(0, 4))
        ttk.Label(prog_frame, textvariable=self.status_var, font=("Segoe UI", 9)).pack(anchor="w")

        # 3. KPI Metrics Summary Cards
        kpi_frame = ttk.Frame(self, padding=(10, 5))
        kpi_frame.pack(fill="x")
        for i in range(4):
            kpi_frame.columnconfigure(i, weight=1)

        self._create_kpi_card(kpi_frame, 0, "Total Files", self.kpi_files_var)
        self._create_kpi_card(kpi_frame, 1, "Storage Used", self.kpi_size_var)
        self._create_kpi_card(kpi_frame, 2, "Directories", self.kpi_dirs_var)
        self._create_kpi_card(kpi_frame, 3, "Scan Duration / Speed", self.kpi_speed_var)

        # 4. Proportional Visual Storage Bar
        bar_frame = ttk.LabelFrame(self, text="Category Storage Proportions", padding=8)
        bar_frame.pack(fill="x", padx=10, pady=5)
        self.canvas_bar = tk.Canvas(bar_frame, height=26, bg="#E0E0E0", highlightthickness=0)
        self.canvas_bar.pack(fill="x", expand=True, pady=(0, 4))
        self.legend_frame = ttk.Frame(bar_frame)
        self.legend_frame.pack(fill="x")

        # 5. Tabbed Detailed Analysis Tables
        tabs_frame = ttk.Frame(self, padding=(10, 5))
        tabs_frame.pack(fill="both", expand=True)

        self.notebook = ttk.Notebook(tabs_frame)
        self.notebook.pack(fill="both", expand=True)

        # Tab 1: Categories Breakdown
        self.tab_categories = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(self.tab_categories, text=" Category Breakdown ")
        self._build_categories_table()

        # Tab 2: Top Extensions
        self.tab_extensions = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(self.tab_extensions, text=" Top File Extensions ")
        self._build_extensions_table()

        # Tab 3: Largest Files
        self.tab_largest = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(self.tab_largest, text=" Top-50 Largest Files ")
        self._build_largest_table()

        # Tab 4: Errors / Warnings
        self.tab_errors = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(self.tab_errors, text=" Scan Warnings / Errors (0) ")
        self._build_errors_table()

    def _create_kpi_card(self, parent: ttk.Widget, col: int, title: str, var: tk.StringVar):
        card = ttk.LabelFrame(parent, text=title, padding=8)
        card.grid(row=0, column=col, padx=4, sticky="nsew")
        lbl = ttk.Label(card, textvariable=var, font=("Segoe UI", 12, "bold"), anchor="center")
        lbl.pack(fill="both", expand=True)

    def _build_categories_table(self):
        cols = ("category", "count", "pct_count", "size", "pct_size")
        self.tree_categories = ttk.Treeview(self.tab_categories, columns=cols, show="headings", height=8)
        self.tree_categories.heading("category", text="Category")
        self.tree_categories.heading("count", text="File Count")
        self.tree_categories.heading("pct_count", text="% Files")
        self.tree_categories.heading("size", text="Total Size")
        self.tree_categories.heading("pct_size", text="% Storage")

        self.tree_categories.column("category", width=180, anchor="w")
        self.tree_categories.column("count", width=110, anchor="e")
        self.tree_categories.column("pct_count", width=90, anchor="e")
        self.tree_categories.column("size", width=130, anchor="e")
        self.tree_categories.column("pct_size", width=90, anchor="e")

        self._attach_scrollbars(self.tab_categories, self.tree_categories)

    def _build_extensions_table(self):
        cols = ("ext", "category", "count", "size", "pct_size")
        self.tree_extensions = ttk.Treeview(self.tab_extensions, columns=cols, show="headings", height=8)
        self.tree_extensions.heading("ext", text="Extension")
        self.tree_extensions.heading("category", text="Category")
        self.tree_extensions.heading("count", text="File Count")
        self.tree_extensions.heading("size", text="Total Size")
        self.tree_extensions.heading("pct_size", text="% Storage")

        self.tree_extensions.column("ext", width=120, anchor="w")
        self.tree_extensions.column("category", width=150, anchor="w")
        self.tree_extensions.column("count", width=110, anchor="e")
        self.tree_extensions.column("size", width=130, anchor="e")
        self.tree_extensions.column("pct_size", width=90, anchor="e")

        self._attach_scrollbars(self.tab_extensions, self.tree_extensions)

    def _build_largest_table(self):
        cols = ("rank", "name", "size", "category", "ext", "path", "mtime")
        self.tree_largest = ttk.Treeview(self.tab_largest, columns=cols, show="headings", height=8)
        self.tree_largest.heading("rank", text="#")
        self.tree_largest.heading("name", text="File Name")
        self.tree_largest.heading("size", text="Size")
        self.tree_largest.heading("category", text="Category")
        self.tree_largest.heading("ext", text="Ext")
        self.tree_largest.heading("path", text="Parent Folder")
        self.tree_largest.heading("mtime", text="Last Modified")

        self.tree_largest.column("rank", width=45, anchor="center")
        self.tree_largest.column("name", width=220, anchor="w")
        self.tree_largest.column("size", width=110, anchor="e")
        self.tree_largest.column("category", width=120, anchor="w")
        self.tree_largest.column("ext", width=70, anchor="center")
        self.tree_largest.column("path", width=300, anchor="w")
        self.tree_largest.column("mtime", width=150, anchor="w")

        self._attach_scrollbars(self.tab_largest, self.tree_largest)

    def _build_errors_table(self):
        cols = ("path", "reason")
        self.tree_errors = ttk.Treeview(self.tab_errors, columns=cols, show="headings", height=8)
        self.tree_errors.heading("path", text="Path")
        self.tree_errors.heading("reason", text="Error Description")
        self.tree_errors.column("path", width=350, anchor="w")
        self.tree_errors.column("reason", width=500, anchor="w")
        self._attach_scrollbars(self.tab_errors, self.tree_errors)

    def _attach_scrollbars(self, parent: ttk.Frame, tree: ttk.Treeview):
        vsb = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(parent, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        parent.rowconfigure(0, weight=1)
        parent.columnconfigure(0, weight=1)

    def _browse(self):
        selected = filedialog.askdirectory(initialdir=self.path_var.get())
        if selected:
            self.path_var.set(selected)

    def _parse_max_depth(self) -> Optional[int]:
        val = self.depth_var.get()
        if "1" in val:
            return 1
        for d in (2, 3, 4, 5):
            if str(d) == val:
                return d
        return None

    def _start_scan(self):
        target = self.path_var.get().strip()
        if not target or not Path(target).is_dir():
            messagebox.showerror("Invalid Directory", "Please select a valid directory.")
            return

        self.btn_scan.config(state="disabled")
        self.btn_cancel.config(state="normal")
        self.progress_bar.start(10)
        self.status_var.set("Scanning directory...")

        max_depth = self._parse_max_depth()

        def _on_prog(count: int, bytes_count: int, curr_path: str):
            self.msg_queue.put(("progress", (count, bytes_count, curr_path)))

        def _on_comp(report: DashboardReport):
            self.msg_queue.put(("complete", report))

        def _on_err(err_msg: str):
            self.msg_queue.put(("error", err_msg))

        self.service.analyze(
            directory=target,
            max_depth=max_depth,
            follow_symlinks=False,
            top_n=50,
            progress_callback=_on_prog,
            on_complete=_on_comp,
            on_error=_on_err,
        )

    def _cancel_scan(self):
        self.service.cancel()
        self.status_var.set("Cancelling scan...")
        self.btn_cancel.config(state="disabled")

    def _poll_queue(self):
        try:
            while True:
                msg_type, payload = self.msg_queue.get_nowait()
                if msg_type == "progress":
                    count, bytes_scanned, current_path = payload
                    short_path = current_path if len(current_path) < 60 else "..." + current_path[-57:]
                    self.status_var.set(f"Scanned {count:,} files ({format_size(bytes_scanned)}) | {short_path}")
                elif msg_type == "complete":
                    self._handle_complete(payload)
                elif msg_type == "error":
                    self._handle_error(payload)
        except queue.Empty:
            pass

        self.after(50, self._poll_queue)

    def _handle_complete(self, report: DashboardReport):
        self.latest_report = report
        self.progress_bar.stop()
        self.btn_scan.config(state="normal")
        self.btn_cancel.config(state="disabled")
        self.btn_export.config(state="normal")

        if report.scan_result.cancelled:
            self.status_var.set(
                f"Scan stopped by user. Found {report.total_files:,} files ({report.total_size_str}) in {report.duration_str}."
            )
        else:
            self.status_var.set(
                f"Scan complete. Found {report.total_files:,} files ({report.total_size_str}) in {report.duration_str}."
            )

        # Update KPI cards
        self.kpi_files_var.set(f"{report.total_files:,}")
        self.kpi_size_var.set(report.total_size_str)
        self.kpi_dirs_var.set(f"{report.total_dirs:,}")
        self.kpi_speed_var.set(f"{report.duration_str} ({report.speed_str})")

        # Update visual proportional bar
        self._render_proportional_bar(report)

        # Update Categories table
        for item in self.tree_categories.get_children():
            self.tree_categories.delete(item)
        for cat in report.categories:
            self.tree_categories.insert(
                "", "end",
                values=(cat.name, f"{cat.file_count:,}", f"{cat.percentage_count:.1f}%", cat.formatted_size, f"{cat.percentage_bytes:.1f}%")
            )

        # Update Extensions table
        for item in self.tree_extensions.get_children():
            self.tree_extensions.delete(item)
        for ext in report.top_extensions:
            self.tree_extensions.insert(
                "", "end",
                values=(ext.extension, ext.category, f"{ext.file_count:,}", ext.formatted_size, f"{ext.percentage_bytes:.1f}%")
            )

        # Update Largest Files table
        for item in self.tree_largest.get_children():
            self.tree_largest.delete(item)
        for rank, f in enumerate(report.scan_result.largest_files, start=1):
            self.tree_largest.insert(
                "", "end",
                values=(rank, f.name, f.formatted_size, f.category, f.extension, str(f.path.parent), f.formatted_mtime)
            )

        # Update Errors tab
        for item in self.tree_errors.get_children():
            self.tree_errors.delete(item)
        for err_path, err_desc in report.scan_result.errors:
            self.tree_errors.insert("", "end", values=(err_path, err_desc))
        self.notebook.tab(self.tab_errors, text=f" Scan Warnings / Errors ({len(report.scan_result.errors)}) ")

    def _handle_error(self, err_msg: str):
        self.progress_bar.stop()
        self.btn_scan.config(state="normal")
        self.btn_cancel.config(state="disabled")
        self.btn_export.config(state="normal")
        self.status_var.set(f"Error: {err_msg}")
        messagebox.showerror("Scan Error", err_msg)

    def _export_report(self):
        if not self.latest_report:
            return
        dest = filedialog.asksaveasfilename(
            title="Export Storage Report",
            defaultextension=".xlsx",
            filetypes=[("Excel Workbook", "*.xlsx"), ("CSV File", "*.csv")]
        )
        if dest:
            try:
                from organix.core.export import ReportExporter
                out = ReportExporter.export_storage_dashboard(self.latest_report, dest)
                messagebox.showinfo("Export Successful", f"Report saved successfully to:\n{out}")
            except Exception as exc:
                messagebox.showerror("Export Failed", str(exc))

    def _render_proportional_bar(self, report: DashboardReport):
        self.canvas_bar.delete("all")
        for widget in self.legend_frame.winfo_children():
            widget.destroy()

        width = self.canvas_bar.winfo_width()
        if width <= 1:
            width = 800  # Fallback initial canvas width

        total_bytes = max(1, report.scan_result.total_bytes)
        current_x = 0

        # Draw proportional segments
        for cat in report.categories:
            if cat.total_bytes == 0:
                continue
            seg_width = int((cat.total_bytes / total_bytes) * width)
            if seg_width < 2:
                seg_width = 2

            self.canvas_bar.create_rectangle(
                current_x, 0, current_x + seg_width, 26,
                fill=cat.color, outline=""
            )
            current_x += seg_width

            # Add to legend
            legend_item = ttk.Frame(self.legend_frame)
            legend_item.pack(side="left", padx=6, pady=2)
            c_box = tk.Canvas(legend_item, width=12, height=12, bg=cat.color, highlightthickness=0)
            c_box.pack(side="left", padx=(0, 4))
            ttk.Label(
                legend_item,
                text=f"{cat.name} ({cat.percentage_bytes:.0f}%)",
                font=("Segoe UI", 8)
            ).pack(side="left")
