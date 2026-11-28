"""
Modern Document Compare & Text Intelligence View Panel.
Side-by-side synchronized document comparison, change highlighting (added, removed, modified),
and diff navigation for PDF, DOCX, and TXT documents.
"""

from __future__ import annotations

import os
import subprocess
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from organix.modules.documents.compare import (
    ComparisonSummary,
    DiffLine,
    DiffType,
    DocumentComparer,
)
from organix.ui.worker import AsyncWorker


class DocCompareView(ttk.Frame):
    """
    Dedicated Side-by-Side Document Comparison Workspace.
    """

    def __init__(self, parent: ttk.Widget):
        super().__init__(parent)
        self.worker = AsyncWorker(self)

        self.doc_a_var = tk.StringVar()
        self.doc_b_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Select Document A and Document B, then click 'Compare Documents'.")
        self.filter_diffs_only_var = tk.BooleanVar(value=False)

        # Metrics
        self.sim_var = tk.StringVar(value="—")
        self.identical_var = tk.StringVar(value="0")
        self.added_var = tk.StringVar(value="0")
        self.removed_var = tk.StringVar(value="0")
        self.modified_var = tk.StringVar(value="0")
        self.nav_status_var = tk.StringVar(value="0 of 0 differences")

        self.current_summary: Optional[ComparisonSummary] = None
        self.current_diff_lines: list[DiffLine] = []
        self.diff_line_indices: list[int] = []  # Indices in current_diff_lines that are diffs
        self.current_diff_nav_idx: int = -1

        self._build_ui()

    def _build_ui(self):
        container = ttk.Frame(self, padding=14)
        container.pack(fill="both", expand=True)

        # 1. Header
        header = ttk.Frame(container)
        header.pack(fill="x", pady=(0, 10))
        ttk.Label(header, text="Document Intelligence & Comparison", style="PageTitle.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Side-by-side text diffing, synchronized navigation, and similarity analysis for PDF, DOCX, and TXT",
            style="PageSubtitle.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        # 2. Controls Card
        card = ttk.LabelFrame(container, text="Documents Under Comparison", style="Card.TLabelframe", padding=10)
        card.pack(fill="x", pady=(0, 8))

        # Document A
        r1 = ttk.Frame(card, style="Surface.TFrame")
        r1.pack(fill="x", pady=(0, 4))
        ttk.Label(r1, text="Document A (Original):", style="CardTitle.TLabel", width=20).pack(side="left")
        ttk.Entry(r1, textvariable=self.doc_a_var, font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(r1, text="Browse A...", command=lambda: self._browse("A")).pack(side="left", padx=(0, 4))
        ttk.Button(r1, text="Show in Explorer", command=lambda: self._reveal("A")).pack(side="left")

        # Document B
        r2 = ttk.Frame(card, style="Surface.TFrame")
        r2.pack(fill="x", pady=(0, 6))
        ttk.Label(r2, text="Document B (Modified):", style="CardTitle.TLabel", width=20).pack(side="left")
        ttk.Entry(r2, textvariable=self.doc_b_var, font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(r2, text="Browse B...", command=lambda: self._browse("B")).pack(side="left", padx=(0, 4))
        ttk.Button(r2, text="Show in Explorer", command=lambda: self._reveal("B")).pack(side="left")

        # Action Buttons Row
        r3 = ttk.Frame(card, style="Surface.TFrame")
        r3.pack(fill="x")

        self.btn_compare = ttk.Button(r3, text="📑 Compare Documents", style="Primary.TButton", command=self.start_compare)
        self.btn_compare.pack(side="left", padx=(0, 8))

        ttk.Button(r3, text="⇄ Swap A & B", command=self._swap_documents).pack(side="left", padx=(0, 16))

        # Diff Navigation & View Filters
        nav_box = ttk.Frame(r3, style="Surface.TFrame")
        nav_box.pack(side="right")

        ttk.Checkbutton(
            nav_box,
            text="Differences Only",
            variable=self.filter_diffs_only_var,
            command=self._render_text_diffs,
        ).pack(side="left", padx=(0, 12))

        self.btn_prev_diff = ttk.Button(nav_box, text="▲ Prev Diff", command=self._nav_prev_diff, state="disabled", width=11)
        self.btn_prev_diff.pack(side="left", padx=(0, 4))

        self.btn_next_diff = ttk.Button(nav_box, text="▼ Next Diff", command=self._nav_next_diff, state="disabled", width=11)
        self.btn_next_diff.pack(side="left", padx=(0, 8))

        self.lbl_nav_pos = ttk.Label(nav_box, textvariable=self.nav_status_var, font=("Segoe UI", 8, "bold"), foreground="#64748B")
        self.lbl_nav_pos.pack(side="left")

        # 3. Progress Bar & Status
        self.progress_bar = ttk.Progressbar(container, mode="indeterminate")
        self.progress_bar.pack(fill="x", pady=(0, 2))
        self.lbl_status = ttk.Label(container, textvariable=self.status_var, style="PageSubtitle.TLabel")
        self.lbl_status.pack(anchor="w", pady=(0, 6))

        # 4. Metrics / Summary Bar
        metrics_bar = ttk.Frame(container)
        metrics_bar.pack(fill="x", pady=(0, 8))
        for i in range(5):
            metrics_bar.columnconfigure(i, weight=1)

        self._build_metric_tile(metrics_bar, 0, "SIMILARITY RATIO", self.sim_var, "#0284C7")
        self._build_metric_tile(metrics_bar, 1, "IDENTICAL LINES", self.identical_var, "#10B981")
        self._build_metric_tile(metrics_bar, 2, "ADDED LINES", self.added_var, "#16A34A")
        self._build_metric_tile(metrics_bar, 3, "REMOVED LINES", self.removed_var, "#DC2626")
        self._build_metric_tile(metrics_bar, 4, "MODIFIED LINES", self.modified_var, "#D97706")

        # 5. Side-by-Side Dual Text Comparison Panels
        panels_frame = ttk.Frame(container)
        panels_frame.pack(fill="both", expand=True)
        panels_frame.columnconfigure(0, weight=1)
        panels_frame.columnconfigure(1, weight=1)
        panels_frame.rowconfigure(0, weight=1)

        # Left: Doc A
        left_box = ttk.LabelFrame(panels_frame, text="Document A (Original)", padding=4)
        left_box.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        self.txt_a, self.txt_lines_a = self._create_code_editor(left_box)

        # Right: Doc B
        right_box = ttk.LabelFrame(panels_frame, text="Document B (Comparison)", padding=4)
        right_box.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        self.txt_b, self.txt_lines_b = self._create_code_editor(right_box)

        # Configure Diff Highlight Tags on both text widgets
        for txt in (self.txt_a, self.txt_b):
            txt.tag_configure("diff_equal", background="#FFFFFF", foreground="#1E293B")
            txt.tag_configure("diff_added", background="#DCFCE7", foreground="#166534")      # Soft Green
            txt.tag_configure("diff_removed", background="#FEE2E2", foreground="#991B1B")    # Soft Red
            txt.tag_configure("diff_modified", background="#FEF3C7", foreground="#92400E")   # Soft Yellow
            txt.tag_configure("diff_empty", background="#F1F5F9", foreground="#94A3B8")      # Soft Gray
            txt.tag_configure("diff_focus", background="#BAE6FD", foreground="#0369A1")      # Blue highlight

    def _build_metric_tile(self, parent: ttk.Frame, col: int, label: str, var: tk.StringVar, color: str):
        tile = ttk.Frame(parent, style="Card.TLabelframe", padding=(8, 6))
        tile.grid(row=0, column=col, sticky="ew", padx=3)
        ttk.Label(tile, text=label, font=("Segoe UI", 7, "bold"), foreground="#64748B").pack(anchor="w")
        lbl_val = ttk.Label(tile, textvariable=var, font=("Segoe UI", 12, "bold"))
        lbl_val.pack(anchor="w", pady=(1, 0))

    def _create_code_editor(self, parent: ttk.Widget) -> tuple[tk.Text, tk.Text]:
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)

        # Line numbers text widget
        txt_lines = tk.Text(
            frame,
            width=5,
            padx=4,
            pady=4,
            takefocus=0,
            border=0,
            background="#F8FAFC",
            foreground="#94A3B8",
            font=("Consolas", 9),
            state="disabled",
            wrap="none",
        )
        txt_lines.pack(side="left", fill="y")

        # Content text widget
        txt_content = tk.Text(
            frame,
            padx=6,
            pady=4,
            wrap="none",
            font=("Consolas", 9),
            background="#FFFFFF",
            foreground="#0F172A",
            border=0,
        )
        txt_content.pack(side="left", fill="both", expand=True)

        # Scrollbar
        sb_y = ttk.Scrollbar(frame, orient="vertical")
        sb_y.pack(side="right", fill="y")

        # Synchronize vertical scrolling
        def _on_scroll(*args):
            txt_lines.yview(*args)
            txt_content.yview(*args)
            # Sync to the other panel if initialized
            if hasattr(self, "txt_a") and hasattr(self, "txt_b"):
                other_content = self.txt_b if txt_content == self.txt_a else self.txt_a
                other_lines = self.txt_lines_b if txt_content == self.txt_a else self.txt_lines_a
                other_content.yview(*args)
                other_lines.yview(*args)

        sb_y.config(command=_on_scroll)
        txt_content.config(yscrollcommand=sb_y.set)

        # Horizontal scrollbar for wide text
        sb_x = ttk.Scrollbar(parent, orient="horizontal", command=txt_content.xview)
        sb_x.pack(fill="x")
        txt_content.config(xscrollcommand=sb_x.set)

        return txt_content, txt_lines

    def _browse(self, target: str):
        filetypes = [
            ("Supported Documents (*.pdf;*.docx;*.txt;*.md)", "*.pdf;*.docx;*.txt;*.md;*.log;*.json;*.csv"),
            ("PDF Documents (*.pdf)", "*.pdf"),
            ("Word Documents (*.docx)", "*.docx"),
            ("Plain Text (*.txt;*.md;*.log)", "*.txt;*.md;*.log"),
            ("All Files (*.*)", "*.*"),
        ]
        chosen = filedialog.askopenfilename(filetypes=filetypes)
        if chosen:
            if target == "A":
                self.doc_a_var.set(chosen)
            else:
                self.doc_b_var.set(chosen)

    def _reveal(self, target: str):
        p_str = (self.doc_a_var if target == "A" else self.doc_b_var).get().strip()
        if not p_str or not Path(p_str).exists():
            messagebox.showwarning("File Missing", "Please select a valid existing file first.")
            return
        try:
            subprocess.Popen(["explorer", f"/select,{Path(p_str).resolve()}"])
        except Exception as e:
            messagebox.showerror("Error", f"Failed to reveal in explorer: {e}")

    def _swap_documents(self):
        a = self.doc_a_var.get()
        b = self.doc_b_var.get()
        self.doc_a_var.set(b)
        self.doc_b_var.set(a)
        if a and b:
            self.start_compare()

    def load_pair(self, path_a: Path | str, path_b: Path | str):
        """Public hook to load and compare two documents directly from other workspaces."""
        self.doc_a_var.set(str(path_a))
        self.doc_b_var.set(str(path_b))
        self.start_compare()

    def start_compare(self):
        p_a = self.doc_a_var.get().strip()
        p_b = self.doc_b_var.get().strip()

        if not p_a or not Path(p_a).is_file():
            messagebox.showerror("Invalid Document A", "Please select an existing file for Document A.")
            return
        if not p_b or not Path(p_b).is_file():
            messagebox.showerror("Invalid Document B", "Please select an existing file for Document B.")
            return

        self.btn_compare.config(state="disabled")
        self.progress_bar.start(10)
        self.status_var.set(f"Extracting and comparing '{Path(p_a).name}' vs '{Path(p_b).name}'...")

        def _task(cancel_event, queue):
            return DocumentComparer.compare_files(p_a, p_b)

        self.worker.start(
            target=_task,
            on_complete=self._on_compare_complete,
            on_error=self._on_compare_error,
            thread_name="OrganixDocCompareWorker",
        )

    def _on_compare_complete(self, result: tuple[ComparisonSummary, list[DiffLine]]):
        self.progress_bar.stop()
        self.btn_compare.config(state="normal")

        summary, diff_lines = result
        self.current_summary = summary
        self.current_diff_lines = diff_lines

        # Update metrics
        self.sim_var.set(summary.similarity_percentage)
        self.identical_var.set(str(summary.identical_lines))
        self.added_var.set(str(summary.added_lines))
        self.removed_var.set(str(summary.removed_lines))
        self.modified_var.set(str(summary.modified_lines))

        self.status_var.set(
            f"Compared {summary.doc_a_name} vs {summary.doc_b_name} — "
            f"{summary.total_diff_blocks} difference blocks detected."
        )

        self._render_text_diffs()

    def _on_compare_error(self, err_msg: str):
        self.progress_bar.stop()
        self.btn_compare.config(state="normal")
        self.status_var.set(f"Comparison failed: {err_msg}")
        messagebox.showerror("Comparison Error", err_msg)

    def _render_text_diffs(self):
        if not self.current_diff_lines:
            return

        diffs_only = self.filter_diffs_only_var.get()

        for txt in (self.txt_a, self.txt_b, self.txt_lines_a, self.txt_lines_b):
            txt.config(state="normal")
            txt.delete("1.0", "end")

        self.diff_line_indices = []
        rendered_row = 1

        for idx, dl in enumerate(self.current_diff_lines):
            if diffs_only and not dl.is_diff:
                continue

            if dl.is_diff:
                self.diff_line_indices.append(rendered_row)

            # Left side (Doc A)
            ln_a_str = f"{dl.line_num_a:4d}\n" if dl.line_num_a is not None else "    \n"
            self.txt_lines_a.insert("end", ln_a_str)

            tag_a = "diff_equal"
            if dl.diff_type == DiffType.REMOVED:
                tag_a = "diff_removed"
            elif dl.diff_type == DiffType.MODIFIED:
                tag_a = "diff_modified"
            elif dl.diff_type == DiffType.ADDED:
                tag_a = "diff_empty"

            txt_a_val = dl.text_a if dl.text_a else (" " if dl.diff_type == DiffType.ADDED else "")
            self.txt_a.insert("end", txt_a_val + "\n", tag_a)

            # Right side (Doc B)
            ln_b_str = f"{dl.line_num_b:4d}\n" if dl.line_num_b is not None else "    \n"
            self.txt_lines_b.insert("end", ln_b_str)

            tag_b = "diff_equal"
            if dl.diff_type == DiffType.ADDED:
                tag_b = "diff_added"
            elif dl.diff_type == DiffType.MODIFIED:
                tag_b = "diff_modified"
            elif dl.diff_type == DiffType.REMOVED:
                tag_b = "diff_empty"

            txt_b_val = dl.text_b if dl.text_b else (" " if dl.diff_type == DiffType.REMOVED else "")
            self.txt_b.insert("end", txt_b_val + "\n", tag_b)

            rendered_row += 1

        for txt in (self.txt_a, self.txt_b, self.txt_lines_a, self.txt_lines_b):
            txt.config(state="disabled")

        total_diffs = len(self.diff_line_indices)
        if total_diffs > 0:
            self.current_diff_nav_idx = 0
            self.btn_prev_diff.config(state="normal")
            self.btn_next_diff.config(state="normal")
            self._update_diff_nav_display()
            self._jump_to_diff_row(self.diff_line_indices[0])
        else:
            self.current_diff_nav_idx = -1
            self.btn_prev_diff.config(state="disabled")
            self.btn_next_diff.config(state="disabled")
            self.nav_status_var.set("No differences detected")

    def _update_diff_nav_display(self):
        total = len(self.diff_line_indices)
        if total == 0:
            self.nav_status_var.set("0 of 0 differences")
        else:
            pos = self.current_diff_nav_idx + 1
            self.nav_status_var.set(f"Difference {pos} of {total}")

    def _nav_prev_diff(self):
        if not self.diff_line_indices:
            return
        self.current_diff_nav_idx = (self.current_diff_nav_idx - 1) % len(self.diff_line_indices)
        self._update_diff_nav_display()
        self._jump_to_diff_row(self.diff_line_indices[self.current_diff_nav_idx])

    def _nav_next_diff(self):
        if not self.diff_line_indices:
            return
        self.current_diff_nav_idx = (self.current_diff_nav_idx + 1) % len(self.diff_line_indices)
        self._update_diff_nav_display()
        self._jump_to_diff_row(self.diff_line_indices[self.current_diff_nav_idx])

    def _jump_to_diff_row(self, row: int):
        index_str = f"{row}.0"
        self.txt_a.see(index_str)
        self.txt_b.see(index_str)
        self.txt_lines_a.see(index_str)
        self.txt_lines_b.see(index_str)
