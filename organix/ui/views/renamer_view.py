"""
Modern Bulk Rename Studio View Panel.
Thread-safe background rule generation and atomic renaming with chunked preview loading.
"""

from __future__ import annotations

import os
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from organix.core.taxonomy import format_size
from organix.modules.renamer.rules import CaseMode, RenameMode, RenameRule
from organix.modules.renamer.service import RenameExecutionResult, RenamePlan, RenamerService
from organix.ui.worker import AsyncWorker, chunked_tree_insert


class RenamerView(ttk.Frame):
    """
    Bulk Rename Studio Workspace.
    Provides rule-based renaming with real-time collision detection and undo safety.
    """

    def __init__(self, parent: ttk.Widget, service: Optional[RenamerService] = None):
        super().__init__(parent)
        self.service = service or RenamerService()
        self.worker = AsyncWorker(self)

        self.folder_var = tk.StringVar(value=os.getcwd())
        self.mode_var = tk.StringVar(value="Find & Replace")
        self.ext_filter_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Select folder, configure renaming rule, and click '1. Preview Rename'.")

        # Find / Replace variables
        self.find_var = tk.StringVar()
        self.replace_var = tk.StringVar()
        self.regex_var = tk.BooleanVar(value=False)
        self.case_sens_var = tk.BooleanVar(value=False)

        # Prefix / Suffix variables
        self.prefix_var = tk.StringVar()
        self.suffix_var = tk.StringVar()

        # Case variables
        self.case_var = tk.StringVar(value="Title Case")

        # Numbering variables
        self.num_prefix_var = tk.StringVar()
        self.num_start_var = tk.StringVar(value="1")
        self.num_padding_var = tk.StringVar(value="3")
        self.num_keep_orig_var = tk.BooleanVar(value=True)

        self.current_plan: Optional[RenamePlan] = None

        self._build_ui()

    def _build_ui(self):
        container = ttk.Frame(self, padding=16)
        container.pack(fill="both", expand=True)

        # 1. Header
        header = ttk.Frame(container)
        header.pack(fill="x", pady=(0, 12))
        ttk.Label(header, text="Bulk Rename Studio", style="PageTitle.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Collision-safe multi-file renaming with pattern matching, numbering, and atomic rollback",
            style="PageSubtitle.TLabel"
        ).pack(anchor="w", pady=(2, 0))

        # 2. Controls Card
        card = ttk.LabelFrame(container, text="Renaming Transformation Configuration", style="Card.TLabelframe", padding=12)
        card.pack(fill="x", pady=(0, 10))

        # Row 1: Folder
        r1 = ttk.Frame(card, style="Surface.TFrame")
        r1.pack(fill="x", pady=(0, 8))
        ttk.Label(r1, text="Target Folder:", style="CardTitle.TLabel", width=14).pack(side="left")
        ttk.Entry(r1, textvariable=self.folder_var, font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(r1, text="Browse...", command=self._browse).pack(side="left")

        # Row 2: Mode & Ext Filter
        r2 = ttk.Frame(card, style="Surface.TFrame")
        r2.pack(fill="x", pady=(0, 8))
        ttk.Label(r2, text="Rename Mode:", style="CardTitle.TLabel", width=14).pack(side="left")
        mode_combo = ttk.Combobox(
            r2,
            textvariable=self.mode_var,
            values=["Find & Replace", "Prefix & Suffix", "Letter Casing", "Sequence Numbering", "Date Stamp"],
            state="readonly",
            width=22
        )
        mode_combo.pack(side="left", padx=(0, 16))
        mode_combo.bind("<<ComboboxSelected>>", lambda e: self._on_mode_change())

        ttk.Label(r2, text="Extensions Filter:").pack(side="left", padx=(0, 6))
        ttk.Entry(r2, textvariable=self.ext_filter_var, width=16).pack(side="left", padx=(0, 4))
        ttk.Label(r2, text="(blank = all)", style="Muted.TLabel").pack(side="left")

        # Dynamic rule parameters container
        self.params_container = ttk.Frame(card, style="Surface.TFrame")
        self.params_container.pack(fill="x", pady=(0, 8))
        self._render_find_replace_params()

        # Action Buttons
        btn_row = ttk.Frame(card, style="Surface.TFrame")
        btn_row.pack(fill="x")
        self.btn_preview = ttk.Button(btn_row, text="1. Preview Rename", style="Primary.TButton", command=self._preview)
        self.btn_preview.pack(side="left", padx=(0, 8))
        self.btn_execute = ttk.Button(btn_row, text="2. Execute Rename", command=self._execute, state="disabled")
        self.btn_execute.pack(side="left")

        # 3. Progress & Status
        self.progress_bar = ttk.Progressbar(container, mode="indeterminate")
        self.progress_bar.pack(fill="x", pady=(0, 4))
        self.lbl_status = ttk.Label(container, textvariable=self.status_var, style="PageSubtitle.TLabel")
        self.lbl_status.pack(anchor="w", pady=(0, 8))

        # 4. Preview Table
        tbl_card = ttk.LabelFrame(container, text="Renaming Transformation Preview & Collision Check", style="Card.TLabelframe", padding=10)
        tbl_card.pack(fill="both", expand=True)

        cols = ("orig", "new", "status", "size")
        self.table = ttk.Treeview(tbl_card, columns=cols, show="headings", height=12)
        self.table.heading("orig", text="Original Filename")
        self.table.heading("new", text="Renamed Filename")
        self.table.heading("status", text="Collision Status")
        self.table.heading("size", text="Size")

        self.table.column("orig", width=360, anchor="w")
        self.table.column("new", width=360, anchor="w")
        self.table.column("status", width=180, anchor="w")
        self.table.column("size", width=100, anchor="e")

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

    def _on_mode_change(self):
        for w in self.params_container.winfo_children():
            w.destroy()

        mode = self.mode_var.get()
        if mode == "Find & Replace":
            self._render_find_replace_params()
        elif mode == "Prefix & Suffix":
            self._render_prefix_suffix_params()
        elif mode == "Letter Casing":
            self._render_casing_params()
        elif mode == "Sequence Numbering":
            self._render_numbering_params()
        elif mode == "Date Stamp":
            self._render_date_params()

    def _render_find_replace_params(self):
        row = ttk.Frame(self.params_container, style="Surface.TFrame")
        row.pack(fill="x")
        ttk.Label(row, text="Find:").pack(side="left", padx=(0, 4))
        ttk.Entry(row, textvariable=self.find_var, width=20).pack(side="left", padx=(0, 12))
        ttk.Label(row, text="Replace with:").pack(side="left", padx=(0, 4))
        ttk.Entry(row, textvariable=self.replace_var, width=20).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(row, text="Regex", variable=self.regex_var).pack(side="left", padx=4)
        ttk.Checkbutton(row, text="Match Case", variable=self.case_sens_var).pack(side="left", padx=4)

    def _render_prefix_suffix_params(self):
        row = ttk.Frame(self.params_container, style="Surface.TFrame")
        row.pack(fill="x")
        ttk.Label(row, text="Prefix:").pack(side="left", padx=(0, 4))
        ttk.Entry(row, textvariable=self.prefix_var, width=20).pack(side="left", padx=(0, 16))
        ttk.Label(row, text="Suffix:").pack(side="left", padx=(0, 4))
        ttk.Entry(row, textvariable=self.suffix_var, width=20).pack(side="left")

    def _render_casing_params(self):
        row = ttk.Frame(self.params_container, style="Surface.TFrame")
        row.pack(fill="x")
        ttk.Label(row, text="Target Case:").pack(side="left", padx=(0, 6))
        ttk.Combobox(
            row, textvariable=self.case_var,
            values=["Title Case", "lowercase", "UPPERCASE", "camelCase"],
            state="readonly", width=18
        ).pack(side="left")

    def _render_numbering_params(self):
        row = ttk.Frame(self.params_container, style="Surface.TFrame")
        row.pack(fill="x")
        ttk.Label(row, text="Prefix:").pack(side="left", padx=(0, 4))
        ttk.Entry(row, textvariable=self.num_prefix_var, width=12).pack(side="left", padx=(0, 10))
        ttk.Label(row, text="Start:").pack(side="left", padx=(0, 4))
        ttk.Entry(row, textvariable=self.num_start_var, width=6).pack(side="left", padx=(0, 10))
        ttk.Label(row, text="Padding:").pack(side="left", padx=(0, 4))
        ttk.Entry(row, textvariable=self.num_padding_var, width=4).pack(side="left", padx=(0, 10))
        ttk.Checkbutton(row, text="Keep Original Stem", variable=self.num_keep_orig_var).pack(side="left")

    def _render_date_params(self):
        row = ttk.Frame(self.params_container, style="Surface.TFrame")
        row.pack(fill="x")
        ttk.Label(row, text="Prepends today's date (YYYY-MM-DD_) to filename stem.", style="Muted.TLabel").pack(side="left")

    def _build_rule(self) -> RenameRule:
        mode_str = self.mode_var.get()
        if mode_str == "Find & Replace":
            return RenameRule(
                mode=RenameMode.FIND_REPLACE,
                find_pattern=self.find_var.get(),
                replace_pattern=self.replace_var.get(),
                use_regex=self.regex_var.get(),
                case_sensitive=self.case_sens_var.get(),
            )
        elif mode_str == "Prefix & Suffix":
            return RenameRule(
                mode=RenameMode.PREFIX_SUFFIX,
                prefix=self.prefix_var.get(),
                suffix=self.suffix_var.get(),
            )
        elif mode_str == "Letter Casing":
            case_map = {
                "Title Case": CaseMode.TITLE,
                "lowercase": CaseMode.LOWER,
                "UPPERCASE": CaseMode.UPPER,
                "camelCase": CaseMode.CAMEL,
            }
            return RenameRule(mode=RenameMode.CHANGE_CASE, case_mode=case_map.get(self.case_var.get(), CaseMode.TITLE))
        elif mode_str == "Sequence Numbering":
            try:
                start = int(self.num_start_var.get().strip())
                pad = int(self.num_padding_var.get().strip())
            except ValueError:
                start, pad = 1, 3
            return RenameRule(
                mode=RenameMode.NUMBERING,
                seq_prefix=self.num_prefix_var.get(),
                start_index=start,
                padding=pad,
                keep_original_name=self.num_keep_orig_var.get(),
            )
        else:
            return RenameRule(mode=RenameMode.DATE_STAMP)

    def _preview(self):
        folder = self.folder_var.get().strip()
        if not folder or not Path(folder).is_dir():
            messagebox.showerror("Invalid Folder", "Please select a valid folder.")
            return

        rule = self._build_rule()
        raw_filter = self.ext_filter_var.get().strip()
        ext_filter = None
        if raw_filter:
            from organix.modules.organizer.rules import parse_extensions_filter
            ext_filter = parse_extensions_filter(raw_filter)

        self.btn_preview.config(state="disabled")
        self.btn_execute.config(state="disabled")
        self.progress_bar.start(10)
        self.status_var.set("Simulating rename transformations in background...")

        def _task(cancel_event, queue):
            return self.service.generate_plan(folder, [rule], extension_filter=ext_filter)

        self.worker.start(
            target=_task,
            on_complete=self._on_preview_ready,
            on_error=self._on_preview_error,
            thread_name="OrganixRenamerPreviewWorker"
        )

    def _on_preview_ready(self, plan: RenamePlan):
        self.progress_bar.stop()
        self.btn_preview.config(state="normal")
        self.current_plan = plan

        for item in self.table.get_children():
            self.table.delete(item)

        rows = []
        for item in plan.items:
            status_text = "✔ Ready to Rename" if item.has_change else "— No Change"
            if item.collision_warning:
                status_text = f"❌ {item.collision_warning}"
            rows.append((item.original_name, item.new_name, status_text, format_size(item.file_size)))

        chunked_tree_insert(self.table, rows, chunk_size=50)

        status_msg = (
            f"Scanned {plan.total_files} files | {plan.changed_count} files will change | "
            f"Collisions: {'YES (Action Blocked)' if plan.has_collisions else 'None (Safe)'}"
        )
        self.status_var.set(status_msg)

        if plan.has_collisions:
            self.btn_execute.config(state="disabled")
            messagebox.showwarning(
                "Naming Conflict Detected",
                "One or more target filenames conflict with existing files or duplicate target names.\n"
                "Execution is safely blocked until the pattern is adjusted."
            )
        elif plan.changed_count == 0:
            self.btn_execute.config(state="disabled")
        else:
            self.btn_execute.config(state="normal")

    def _on_preview_error(self, err_msg: str):
        self.progress_bar.stop()
        self.btn_preview.config(state="normal")
        self.btn_execute.config(state="disabled")
        self.status_var.set(f"Preview failed: {err_msg}")
        messagebox.showerror("Preview Failed", err_msg)

    def _execute(self):
        if not self.current_plan or not self.current_plan.is_safe_to_execute:
            return

        plan = self.current_plan
        confirm = messagebox.askyesno(
            "Confirm Bulk Rename",
            f"Rename {plan.changed_count} file(s) in:\n\n{plan.target_folder}\n\n"
            "This operation is recorded in the transaction history and can be undone.\n\n"
            "Proceed with renaming?"
        )
        if not confirm:
            return

        self.btn_preview.config(state="disabled")
        self.btn_execute.config(state="disabled")
        self.progress_bar.start(10)
        self.status_var.set(f"Renaming {plan.changed_count} files in background...")

        def _exec_task(cancel_event, queue):
            return self.service.execute_plan(plan)

        self.worker.start(
            target=_exec_task,
            on_complete=self._on_execute_complete,
            on_error=self._on_execute_error,
            thread_name="OrganixRenamerExecWorker"
        )

    def _on_execute_complete(self, res: RenameExecutionResult):
        self.progress_bar.stop()
        self.btn_preview.config(state="normal")
        self.btn_execute.config(state="disabled")
        self.current_plan = None

        for item in self.table.get_children():
            self.table.delete(item)

        if res.auto_rolled_back:
            messagebox.showerror(
                "Rename Failed — Rolled Back",
                f"An error occurred during renaming. All operations have been rolled back.\n\n"
                + "\n".join(res.errors[:10])
            )
            self.status_var.set("Operation failed and was completely rolled back.")
        else:
            messagebox.showinfo(
                "Rename Complete",
                f"Successfully renamed {res.renamed_count} files.\nBatch ID: {res.batch_id}"
            )
            self.status_var.set(f"Successfully renamed {res.renamed_count} files.")

    def _on_execute_error(self, err_msg: str):
        self.progress_bar.stop()
        self.btn_preview.config(state="normal")
        self.status_var.set(f"Execution error: {err_msg}")
        messagebox.showerror("Execution Error", err_msg)
