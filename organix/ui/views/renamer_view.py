"""
Bulk Rename Studio View Panel.
"""

from __future__ import annotations

import os
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from organix.modules.renamer.rules import CaseMode, RenameMode, RenameRule
from organix.modules.renamer.service import RenamePlan, RenamerService


class RenamerView(ttk.Frame):
    """
    Bulk Rename Studio featuring:
    - Multiple transformation modes (Find/Replace, Prefix/Suffix, Numbering, Case, Date)
    - Live dry-run preview with full collision detection
    - Safe execution with transaction logging and automatic rollback on failure
    """

    def __init__(self, parent: ttk.Widget, service: Optional[RenamerService] = None):
        super().__init__(parent)
        self.service = service or RenamerService()

        self.folder_var = tk.StringVar(value=os.getcwd())
        self.mode_var = tk.StringVar(value="Find & Replace")
        self.ext_filter_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Select folder, configure rules, and click '1. Preview Rename'.")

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
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill="both", expand=True)

        # 1. Header
        ttk.Label(
            outer,
            text="Bulk Rename Studio — Safe Multi-File Transformations",
            font=("Segoe UI", 14, "bold"),
            foreground="#1A237E"
        ).pack(anchor="w", pady=(0, 6))

        # 2. Folder Row
        folder_row = ttk.Frame(outer)
        folder_row.pack(fill="x", pady=4)
        ttk.Label(folder_row, text="Folder:", width=8).pack(side="left")
        ttk.Entry(folder_row, textvariable=self.folder_var).pack(
            side="left", fill="x", expand=True, padx=(0, 8)
        )
        ttk.Button(folder_row, text="Browse...", command=self._browse).pack(side="left")

        # 3. Rule Settings Card
        settings = ttk.LabelFrame(outer, text="Renaming Transformation Rule", padding=10)
        settings.pack(fill="x", pady=6)

        mode_row = ttk.Frame(settings)
        mode_row.pack(fill="x", pady=(0, 8))
        ttk.Label(mode_row, text="Mode:", width=8).pack(side="left")
        mode_combo = ttk.Combobox(
            mode_row,
            textvariable=self.mode_var,
            values=["Find & Replace", "Prefix & Suffix", "Letter Casing", "Sequence Numbering", "Date Stamp"],
            state="readonly",
            width=22
        )
        mode_combo.pack(side="left", padx=(0, 15))
        mode_combo.bind("<<ComboboxSelected>>", lambda e: self._on_mode_change())

        ttk.Label(mode_row, text="Extensions Filter:").pack(side="left", padx=(10, 4))
        ttk.Entry(mode_row, textvariable=self.ext_filter_var, width=18).pack(side="left")
        ttk.Label(mode_row, text="(blank = all)", font=("Segoe UI", 8), foreground="#666666").pack(side="left", padx=4)

        # Container for dynamic rule parameters
        self.params_container = ttk.Frame(settings)
        self.params_container.pack(fill="x")
        self._render_mode_params()

        # 4. Action Buttons Bar
        actions = ttk.Frame(outer)
        actions.pack(fill="x", pady=6)
        ttk.Button(actions, text="1. Preview Rename Plan", command=self._preview).pack(
            side="left", padx=(0, 8)
        )
        self.btn_execute = ttk.Button(
            actions, text="2. Execute Rename",
            command=self._execute, state="disabled"
        )
        self.btn_execute.pack(side="left")

        # 5. Preview Table
        preview_frame = ttk.Frame(outer)
        preview_frame.pack(fill="both", expand=True, pady=6)

        cols = ("orig", "new", "status", "size")
        self.table = ttk.Treeview(preview_frame, columns=cols, show="headings", height=12)
        self.table.heading("orig", text="Original Filename")
        self.table.heading("new", text="New Proposed Filename")
        self.table.heading("status", text="Safety Status")
        self.table.heading("size", text="Size")

        self.table.column("orig", width=340, anchor="w")
        self.table.column("new", width=340, anchor="w")
        self.table.column("status", width=220, anchor="w")
        self.table.column("size", width=90, anchor="e")

        vsb = ttk.Scrollbar(preview_frame, orient="vertical", command=self.table.yview)
        hsb = ttk.Scrollbar(preview_frame, orient="horizontal", command=self.table.xview)
        self.table.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.table.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        preview_frame.rowconfigure(0, weight=1)
        preview_frame.columnconfigure(0, weight=1)

        # 6. Status Label
        ttk.Label(outer, textvariable=self.status_var, font=("Segoe UI", 9)).pack(anchor="w", pady=(4, 0))

    def _browse(self):
        selected = filedialog.askdirectory(initialdir=self.folder_var.get())
        if selected:
            self.folder_var.set(selected)
            self._clear_plan()

    def _clear_plan(self):
        self.current_plan = None
        self.btn_execute.config(state="disabled")
        for item in self.table.get_children():
            self.table.delete(item)

    def _on_mode_change(self):
        self._clear_plan()
        self._render_mode_params()

    def _render_mode_params(self):
        for w in self.params_container.winfo_children():
            w.destroy()

        mode = self.mode_var.get()

        if mode == "Find & Replace":
            f = ttk.Frame(self.params_container)
            f.pack(fill="x")
            ttk.Label(f, text="Find:").pack(side="left", padx=(0, 4))
            ttk.Entry(f, textvariable=self.find_var, width=20).pack(side="left", padx=(0, 15))

            ttk.Label(f, text="Replace:").pack(side="left", padx=(0, 4))
            ttk.Entry(f, textvariable=self.replace_var, width=20).pack(side="left", padx=(0, 15))

            ttk.Checkbutton(f, text="Use Regex", variable=self.regex_var).pack(side="left", padx=(0, 10))
            ttk.Checkbutton(f, text="Case Sensitive", variable=self.case_sens_var).pack(side="left")

        elif mode == "Prefix & Suffix":
            f = ttk.Frame(self.params_container)
            f.pack(fill="x")
            ttk.Label(f, text="Prefix:").pack(side="left", padx=(0, 4))
            ttk.Entry(f, textvariable=self.prefix_var, width=20).pack(side="left", padx=(0, 20))

            ttk.Label(f, text="Suffix (before ext):").pack(side="left", padx=(0, 4))
            ttk.Entry(f, textvariable=self.suffix_var, width=20).pack(side="left")

        elif mode == "Letter Casing":
            f = ttk.Frame(self.params_container)
            f.pack(fill="x")
            ttk.Label(f, text="Transform:").pack(side="left", padx=(0, 8))
            for opt in ("Title Case", "lowercase", "UPPERCASE", "camelCase"):
                ttk.Radiobutton(f, text=opt, value=opt, variable=self.case_var).pack(side="left", padx=8)

        elif mode == "Sequence Numbering":
            f = ttk.Frame(self.params_container)
            f.pack(fill="x")
            ttk.Label(f, text="Prefix:").pack(side="left", padx=(0, 4))
            ttk.Entry(f, textvariable=self.num_prefix_var, width=14).pack(side="left", padx=(0, 12))

            ttk.Label(f, text="Start:").pack(side="left", padx=(0, 4))
            ttk.Entry(f, textvariable=self.num_start_var, width=6).pack(side="left", padx=(0, 12))

            ttk.Label(f, text="Digits:").pack(side="left", padx=(0, 4))
            ttk.Spinbox(f, from_=1, to=8, textvariable=self.num_padding_var, width=5).pack(side="left", padx=(0, 15))

            ttk.Checkbutton(f, text="Append to Original Name", variable=self.num_keep_orig_var).pack(side="left")

        elif mode == "Date Stamp":
            f = ttk.Frame(self.params_container)
            f.pack(fill="x")
            ttk.Label(f, text="Adds current date stamp (YYYY-MM-DD) to all matching filenames.").pack(side="left")

    def _build_rule(self) -> RenameRule:
        mode = self.mode_var.get()
        if mode == "Find & Replace":
            return RenameRule(
                mode=RenameMode.FIND_REPLACE,
                find_text=self.find_var.get(),
                replace_text=self.replace_var.get(),
                use_regex=self.regex_var.get(),
                case_sensitive=self.case_sens_var.get(),
            )
        elif mode == "Prefix & Suffix":
            return RenameRule(
                mode=RenameMode.PREFIX_SUFFIX,
                prefix=self.prefix_var.get(),
                suffix=self.suffix_var.get(),
            )
        elif mode == "Letter Casing":
            c_mode = CaseMode.TITLE_CASE
            val = self.case_var.get()
            if val == "lowercase":
                c_mode = CaseMode.LOWERCASE
            elif val == "UPPERCASE":
                c_mode = CaseMode.UPPERCASE
            elif val == "camelCase":
                c_mode = CaseMode.CAMEL_CASE
            return RenameRule(mode=RenameMode.CHANGE_CASE, case_mode=c_mode)
        elif mode == "Sequence Numbering":
            try:
                start = int(self.num_start_var.get().strip())
            except ValueError:
                start = 1
            try:
                pad = int(self.num_padding_var.get().strip())
            except ValueError:
                pad = 3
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
            messagebox.showerror("Invalid Folder", "Please select an existing folder.")
            return

        rule = self._build_rule()
        ext_filter = None
        raw_filter = self.ext_filter_var.get().strip()
        if raw_filter:
            from organix.modules.organizer.rules import parse_extensions_filter
            ext_filter = parse_extensions_filter(raw_filter)

        try:
            plan = self.service.generate_plan(folder, [rule], extension_filter=ext_filter)
        except Exception as exc:
            messagebox.showerror("Preview Failed", str(exc))
            return

        self.current_plan = plan
        self._clear_plan()
        self.current_plan = plan

        from organix.core.taxonomy import format_size
        for item in plan.items:
            status_text = "✔ Ready to Rename" if item.has_change else "— No Change"
            if item.collision_warning:
                status_text = f"❌ {item.collision_warning}"

            self.table.insert(
                "", "end",
                values=(item.original_name, item.new_name, status_text, format_size(item.file_size))
            )

        status_msg = (
            f"Scanned {plan.total_files} files | {plan.changed_count} files will change | "
            f"Collisions: {'YES (Action Blocked)' if plan.has_collisions else 'None (Safe)'}"
        )
        self.status_var.set(status_msg)

        if plan.has_collisions:
            self.btn_execute.config(state="disabled")
            messagebox.showwarning(
                "Naming Conflict Detected",
                "One or more target filenames conflict with existing files or duplicates in the batch.\n"
                "Execution is blocked until the conflict is resolved."
            )
        elif plan.changed_count == 0:
            self.btn_execute.config(state="disabled")
            self.status_var.set("No files matched rule changes.")
        else:
            self.btn_execute.config(state="normal")

    def _execute(self):
        if not self.current_plan or not self.current_plan.is_safe_to_execute:
            return

        plan = self.current_plan
        confirmation = messagebox.askyesno(
            "Confirm Bulk Rename",
            f"Rename {plan.changed_count} file(s) in:\n\n{plan.target_folder}\n\n"
            "This operation will be recorded in the Operation History and can be undone.\n\n"
            "Proceed with renaming?"
        )
        if not confirmation:
            return

        res = self.service.execute_plan(plan)
        self._clear_plan()

        if res.auto_rolled_back:
            messagebox.showerror(
                "Rename Failed — Rolled Back",
                f"An error occurred during renaming. All operations have been rolled back to their original names.\n\n"
                + "\n".join(res.errors[:10])
            )
            self.status_var.set("Operation failed and was completely rolled back.")
        else:
            messagebox.showinfo(
                "Rename Complete",
                f"Successfully renamed {res.renamed_count} files.\nBatch ID: {res.batch_id}"
            )
            self.status_var.set(f"Successfully renamed {res.renamed_count} files (Batch: {res.batch_id}).")
