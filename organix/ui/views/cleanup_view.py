"""
Intelligent Cleanup Assistant & Duplicate Finder View Panel.
"""

from __future__ import annotations

import os
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from organix.core.taxonomy import format_size
from organix.modules.cleanup.duplicates import DuplicateFinder, DuplicateGroup, SelectionStrategy
from organix.modules.cleanup.service import CleanupService
from organix.modules.cleanup.stale import CleanupCategory, CleanupItem


class CleanupView(ttk.Frame):
    """
    Intelligent Cleanup Assistant & Duplicate Finder Workspace.
    """

    def __init__(self, parent: ttk.Widget, service: Optional[CleanupService] = None):
        super().__init__(parent)
        self.service = service or CleanupService()

        self.folder_var = tk.StringVar(value=os.getcwd())
        self.status_var = tk.StringVar(value="Select folder and choose an analysis tool.")

        # Duplicate variables
        self.min_dup_size_var = tk.StringVar(value="1")
        self.duplicate_groups: list[DuplicateGroup] = []
        self.selected_duplicate_paths: set[Path] = set()

        # Stale variables
        self.opt_temp_var = tk.BooleanVar(value=True)
        self.opt_empty_files_var = tk.BooleanVar(value=True)
        self.opt_empty_dirs_var = tk.BooleanVar(value=True)
        self.opt_old_var = tk.BooleanVar(value=False)
        self.old_days_var = tk.StringVar(value="90")
        self.stale_items: list[CleanupItem] = []
        self.selected_stale_paths: set[Path] = set()

        self._build_ui()

    def _build_ui(self):
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill="both", expand=True)

        # 1. Header
        ttk.Label(
            outer,
            text="Intelligent Cleanup Assistant — Duplicates, Temp Files & Empty Folders",
            font=("Segoe UI", 14, "bold"),
            foreground="#1A237E"
        ).pack(anchor="w", pady=(0, 6))

        # 2. Folder Row
        folder_row = ttk.Frame(outer)
        folder_row.pack(fill="x", pady=4)
        ttk.Label(folder_row, text="Target Folder:", width=12).pack(side="left")
        ttk.Entry(folder_row, textvariable=self.folder_var).pack(
            side="left", fill="x", expand=True, padx=(0, 8)
        )
        ttk.Button(folder_row, text="Browse...", command=self._browse).pack(side="left")

        # 3. Notebook for Sub-Tools
        self.notebook = ttk.Notebook(outer)
        self.notebook.pack(fill="both", expand=True, pady=6)

        # Tab A: Duplicate Finder
        self.tab_duplicates = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(self.tab_duplicates, text=" 👯 Exact Duplicate Finder ")
        self._build_duplicates_tab()

        # Tab B: Stale & Empty Cleanup
        self.tab_stale = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(self.tab_stale, text=" 🧹 Temp, Junk & Empty Folders ")
        self._build_stale_tab()

        # 4. Status Bar
        ttk.Label(outer, textvariable=self.status_var, font=("Segoe UI", 9)).pack(anchor="w", pady=(4, 0))

    def _build_duplicates_tab(self):
        ctrls = ttk.Frame(self.tab_duplicates)
        ctrls.pack(fill="x", pady=(0, 6))

        ttk.Label(ctrls, text="Min File Size (KB):").pack(side="left", padx=(0, 4))
        ttk.Entry(ctrls, textvariable=self.min_dup_size_var, width=6).pack(side="left", padx=(0, 15))

        self.btn_find_dups = ttk.Button(ctrls, text="▶ Scan for Exact Duplicates", command=self._find_duplicates)
        self.btn_find_dups.pack(side="left", padx=(0, 10))

        # Selection strategies
        btn_box = ttk.Frame(ctrls)
        btn_box.pack(side="right")
        ttk.Button(btn_box, text="Auto-Select: Keep Newest", command=lambda: self._apply_dup_strategy(SelectionStrategy.KEEP_NEWEST)).pack(side="left", padx=3)
        ttk.Button(btn_box, text="Keep Oldest", command=lambda: self._apply_dup_strategy(SelectionStrategy.KEEP_OLDEST)).pack(side="left", padx=3)
        ttk.Button(btn_box, text="Clear", command=self._clear_dup_selection).pack(side="left", padx=3)

        # Table
        tbl_frame = ttk.Frame(self.tab_duplicates)
        tbl_frame.pack(fill="both", expand=True, pady=4)

        cols = ("select", "group", "file", "size", "folder")
        self.tree_dups = ttk.Treeview(tbl_frame, columns=cols, show="headings", height=10)
        self.tree_dups.heading("select", text="Marked")
        self.tree_dups.heading("group", text="Group")
        self.tree_dups.heading("file", text="Filename")
        self.tree_dups.heading("size", text="Size")
        self.tree_dups.heading("folder", text="Folder")

        self.tree_dups.column("select", width=70, anchor="center")
        self.tree_dups.column("group", width=80, anchor="center")
        self.tree_dups.column("file", width=260, anchor="w")
        self.tree_dups.column("size", width=100, anchor="e")
        self.tree_dups.column("folder", width=420, anchor="w")

        vsb = ttk.Scrollbar(tbl_frame, orient="vertical", command=self.tree_dups.yview)
        hsb = ttk.Scrollbar(tbl_frame, orient="horizontal", command=self.tree_dups.xview)
        self.tree_dups.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree_dups.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        tbl_frame.rowconfigure(0, weight=1)
        tbl_frame.columnconfigure(0, weight=1)

        # Toggle selection on click
        self.tree_dups.bind("<Double-1>", self._toggle_dup_item)

        # Bottom Action Bar
        act_bar = ttk.Frame(self.tab_duplicates)
        act_bar.pack(fill="x", pady=(6, 0))
        self.lbl_dup_summary = ttk.Label(act_bar, text="0 duplicate sets found.", font=("Segoe UI", 9, "bold"))
        self.lbl_dup_summary.pack(side="left")

        self.btn_recycle_dups = ttk.Button(
            act_bar, text="🗑 Send Marked Duplicates to Recycle Bin",
            command=self._recycle_marked_dups, state="disabled"
        )
        self.btn_recycle_dups.pack(side="right")

    def _build_stale_tab(self):
        opts_box = ttk.LabelFrame(self.tab_stale, text="Cleanup Search Options", padding=8)
        opts_box.pack(fill="x", pady=(0, 6))

        r1 = ttk.Frame(opts_box)
        r1.pack(fill="x", pady=2)
        ttk.Checkbutton(r1, text="Temporary & Cache files (.tmp, .bak, Thumbs.db)", variable=self.opt_temp_var).pack(side="left", padx=(0, 15))
        ttk.Checkbutton(r1, text="Empty 0-Byte files", variable=self.opt_empty_files_var).pack(side="left", padx=(0, 15))
        ttk.Checkbutton(r1, text="Empty directories", variable=self.opt_empty_dirs_var).pack(side="left")

        r2 = ttk.Frame(opts_box)
        r2.pack(fill="x", pady=2)
        ttk.Checkbutton(r2, text="Old, untouched files older than:", variable=self.opt_old_var).pack(side="left", padx=(0, 4))
        ttk.Entry(r2, textvariable=self.old_days_var, width=5).pack(side="left", padx=(0, 4))
        ttk.Label(r2, text="days").pack(side="left", padx=(0, 20))

        self.btn_scan_stale = ttk.Button(r2, text="▶ Scan for Cleanup Items", command=self._scan_stale)
        self.btn_scan_stale.pack(side="right")

        # Table
        tbl_frame = ttk.Frame(self.tab_stale)
        tbl_frame.pack(fill="both", expand=True, pady=4)

        cols = ("select", "cat", "name", "size", "reason", "path")
        self.tree_stale = ttk.Treeview(tbl_frame, columns=cols, show="headings", height=10)
        self.tree_stale.heading("select", text="Marked")
        self.tree_stale.heading("cat", text="Type")
        self.tree_stale.heading("name", text="Name")
        self.tree_stale.heading("size", text="Size")
        self.tree_stale.heading("reason", text="Recommendation Reason")
        self.tree_stale.heading("path", text="Full Path")

        self.tree_stale.column("select", width=70, anchor="center")
        self.tree_stale.column("cat", width=120, anchor="w")
        self.tree_stale.column("name", width=200, anchor="w")
        self.tree_stale.column("size", width=90, anchor="e")
        self.tree_stale.column("reason", width=220, anchor="w")
        self.tree_stale.column("path", width=360, anchor="w")

        vsb = ttk.Scrollbar(tbl_frame, orient="vertical", command=self.tree_stale.yview)
        hsb = ttk.Scrollbar(tbl_frame, orient="horizontal", command=self.tree_stale.xview)
        self.tree_stale.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree_stale.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        tbl_frame.rowconfigure(0, weight=1)
        tbl_frame.columnconfigure(0, weight=1)

        self.tree_stale.bind("<Double-1>", self._toggle_stale_item)

        # Action Bar
        act_bar2 = ttk.Frame(self.tab_stale)
        act_bar2.pack(fill="x", pady=(6, 0))
        self.lbl_stale_summary = ttk.Label(act_bar2, text="0 cleanup items found.", font=("Segoe UI", 9, "bold"))
        self.lbl_stale_summary.pack(side="left")

        ttk.Button(act_bar2, text="Select All", command=self._select_all_stale).pack(side="left", padx=10)
        ttk.Button(act_bar2, text="Clear All", command=self._clear_stale_selection).pack(side="left")

        self.btn_recycle_stale = ttk.Button(
            act_bar2, text="🗑 Clean Marked Items (Recycle Bin / Delete Empty Dirs)",
            command=self._execute_stale_cleanup, state="disabled"
        )
        self.btn_recycle_stale.pack(side="right")

    def _browse(self):
        selected = filedialog.askdirectory(initialdir=self.folder_var.get())
        if selected:
            self.folder_var.set(selected)

    # --- Duplicate Finder Logic ---
    def _find_duplicates(self):
        target = self.folder_var.get().strip()
        if not target or not Path(target).is_dir():
            messagebox.showerror("Invalid Directory", "Please select an existing directory.")
            return

        try:
            min_kb = int(self.min_dup_size_var.get().strip())
        except ValueError:
            min_kb = 1

        self.status_var.set("Scanning for duplicates (3-stage verification)...")
        self.update_idletasks()

        groups = self.service.find_duplicates(target, min_size_bytes=min_kb * 1024)
        self.duplicate_groups = groups
        self.selected_duplicate_paths.clear()

        self._render_duplicates()

    def _render_duplicates(self):
        for item in self.tree_dups.get_children():
            self.tree_dups.delete(item)

        total_dups = sum(g.duplicate_count for g in self.duplicate_groups)
        total_recov = sum(g.recoverable_bytes for g in self.duplicate_groups)

        self.lbl_dup_summary.config(
            text=f"Found {len(self.duplicate_groups)} duplicate sets ({total_dups} redundant files, {format_size(total_recov)} recoverable)"
        )
        self.status_var.set(f"Found {len(self.duplicate_groups)} duplicate sets.")

        for g_idx, group in enumerate(self.duplicate_groups, start=1):
            for p in group.files:
                is_marked = p in self.selected_duplicate_paths
                mark_str = "🗑 [YES]" if is_marked else "— [Keep]"
                self.tree_dups.insert(
                    "", "end",
                    iid=str(p),
                    values=(mark_str, f"Set #{g_idx}", p.name, group.formatted_size, str(p.parent))
                )

        self.btn_recycle_dups.config(state="normal" if self.selected_duplicate_paths else "disabled")

    def _toggle_dup_item(self, event):
        item_id = self.tree_dups.focus()
        if not item_id:
            return
        p = Path(item_id)
        if p in self.selected_duplicate_paths:
            self.selected_duplicate_paths.remove(p)
        else:
            self.selected_duplicate_paths.add(p)
        self._render_duplicates()

    def _apply_dup_strategy(self, strategy: SelectionStrategy):
        self.selected_duplicate_paths.clear()
        for g in self.duplicate_groups:
            removable = DuplicateFinder.select_removable_files(g, strategy)
            self.selected_duplicate_paths.update(removable)
        self._render_duplicates()

    def _clear_dup_selection(self):
        self.selected_duplicate_paths.clear()
        self._render_duplicates()

    def _recycle_marked_dups(self):
        if not self.selected_duplicate_paths:
            return

        confirm = messagebox.askyesno(
            "Confirm Recycle Bin Cleanup",
            f"Send {len(self.selected_duplicate_paths)} marked duplicate file(s) to the Windows Recycle Bin?\n\n"
            "Original master copies will be safely preserved.\n"
            "This operation will be recorded in Operation History and can be undone."
        )
        if not confirm:
            return

        res = self.service.execute_cleanup(files_to_recycle=list(self.selected_duplicate_paths))
        messagebox.showinfo("Cleanup Complete", f"Sent {res.trashed_count} duplicate files to the Recycle Bin.")
        self._find_duplicates()

    # --- Stale & Empty Cleanup Logic ---
    def _scan_stale(self):
        target = self.folder_var.get().strip()
        if not target or not Path(target).is_dir():
            messagebox.showerror("Invalid Directory", "Please select an existing directory.")
            return

        try:
            old_days = int(self.old_days_var.get().strip())
        except ValueError:
            old_days = 90

        self.status_var.set("Scanning for cleanup opportunities...")
        self.update_idletasks()

        items = self.service.find_stale_items(
            root_dir=target,
            find_temp=self.opt_temp_var.get(),
            find_empty_files=self.opt_empty_files_var.get(),
            find_empty_dirs=self.opt_empty_dirs_var.get(),
            find_old=self.opt_old_var.get(),
            old_days_threshold=old_days,
        )
        self.stale_items = items
        self.selected_stale_paths = set(item.path for item in items)  # select all by default for user review

        self._render_stale()

    def _render_stale(self):
        for item in self.tree_stale.get_children():
            self.tree_stale.delete(item)

        total_size = sum(it.size for it in self.stale_items)
        self.lbl_stale_summary.config(
            text=f"Found {len(self.stale_items)} cleanup items ({format_size(total_size)})"
        )
        self.status_var.set(f"Found {len(self.stale_items)} items. Double-click row to toggle selection.")

        for it in self.stale_items:
            is_marked = it.path in self.selected_stale_paths
            mark_str = "🗑 [YES]" if is_marked else "— [Skip]"
            cat_label = {
                CleanupCategory.TEMP_FILE: "Temp / Cache",
                CleanupCategory.EMPTY_FILE: "0-Byte File",
                CleanupCategory.EMPTY_DIR: "Empty Folder",
                CleanupCategory.OLD_UNUSED: "Old File",
            }.get(it.category, str(it.category))

            self.tree_stale.insert(
                "", "end",
                iid=str(it.path),
                values=(mark_str, cat_label, it.path.name, it.formatted_size, it.reason, str(it.path))
            )

        self.btn_recycle_stale.config(state="normal" if self.selected_stale_paths else "disabled")

    def _toggle_stale_item(self, event):
        item_id = self.tree_stale.focus()
        if not item_id:
            return
        p = Path(item_id)
        if p in self.selected_stale_paths:
            self.selected_stale_paths.remove(p)
        else:
            self.selected_stale_paths.add(p)
        self._render_stale()

    def _select_all_stale(self):
        self.selected_stale_paths = set(it.path for it in self.stale_items)
        self._render_stale()

    def _clear_stale_selection(self):
        self.selected_stale_paths.clear()
        self._render_stale()

    def _execute_stale_cleanup(self):
        if not self.selected_stale_paths:
            return

        files = [p for p in self.selected_stale_paths if p.is_file()]
        dirs = [p for p in self.selected_stale_paths if p.is_dir()]

        confirm = messagebox.askyesno(
            "Confirm Cleanup Execution",
            f"Process {len(files)} files (send to Recycle Bin) and {len(dirs)} empty folders (remove)?\n\n"
            "This operation will be logged to Operation History."
        )
        if not confirm:
            return

        res = self.service.execute_cleanup(
            files_to_recycle=files,
            empty_dirs_to_remove=dirs,
        )

        messagebox.showinfo(
            "Cleanup Complete",
            f"Recycled {res.trashed_count} files.\nRemoved {res.deleted_dirs_count} empty folders."
        )
        self._scan_stale()
