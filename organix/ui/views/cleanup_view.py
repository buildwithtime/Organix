"""
Modern Intelligent Cleanup Assistant & Duplicate Finder View Panel.
Thread-safe background 3-stage hashing, stale file discovery, and Recycle Bin routing.
"""

from __future__ import annotations

import os
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Callable, Optional

from organix.core.taxonomy import format_size
from organix.modules.cleanup.duplicates import DuplicateGroup, SelectionStrategy
from organix.modules.cleanup.service import CleanupService
from organix.modules.cleanup.stale import CleanupCategory, CleanupItem
from organix.modules.documents.similarity import SimilarDocumentPair, SimilarityTier
from organix.ui.worker import AsyncWorker, chunked_tree_insert


class CleanupView(ttk.Frame):
    """
    Intelligent Cleanup Assistant & Duplicate Finder Workspace.
    Provides non-blocking exact duplicate scanning, similar document analysis,
    and non-destructive trash routing.
    """

    def __init__(
        self,
        parent: ttk.Widget,
        service: Optional[CleanupService] = None,
        open_doc_compare_cb: Optional[Callable[[Path, Path], None]] = None,
    ):
        super().__init__(parent)
        self.service = service or CleanupService()
        self.open_doc_compare_cb = open_doc_compare_cb
        self.worker = AsyncWorker(self)

        self.folder_var = tk.StringVar(value=os.getcwd())
        self.status_var = tk.StringVar(value="Select folder and choose an analysis tool below.")

        # Duplicate variables
        self.dup_mode_var = tk.StringVar(value="Exact Byte Duplicates")
        self.min_dup_size_var = tk.StringVar(value="1")
        self.duplicate_groups: list[DuplicateGroup] = []
        self.similar_pairs: list[SimilarDocumentPair] = []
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
        container = ttk.Frame(self, padding=16)
        container.pack(fill="both", expand=True)

        # 1. Header
        header = ttk.Frame(container)
        header.pack(fill="x", pady=(0, 12))
        ttk.Label(header, text="Intelligent Cleanup & Duplicate Finder", style="PageTitle.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Identify exact duplicate files, temporary artifacts, and empty directories safely",
            style="PageSubtitle.TLabel"
        ).pack(anchor="w", pady=(2, 0))

        # 2. Folder Selection Card
        card = ttk.LabelFrame(container, text="Target Cleanup Directory", style="Card.TLabelframe", padding=12)
        card.pack(fill="x", pady=(0, 10))

        r1 = ttk.Frame(card, style="Surface.TFrame")
        r1.pack(fill="x")
        ttk.Label(r1, text="Target Folder:", style="CardTitle.TLabel", width=14).pack(side="left")
        ttk.Entry(r1, textvariable=self.folder_var, font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(r1, text="Browse...", command=self._browse).pack(side="left")

        # 3. Progress Bar & Status
        self.progress_bar = ttk.Progressbar(container, mode="indeterminate")
        self.progress_bar.pack(fill="x", pady=(0, 4))
        self.lbl_status = ttk.Label(container, textvariable=self.status_var, style="PageSubtitle.TLabel")
        self.lbl_status.pack(anchor="w", pady=(0, 8))

        # 4. Notebook for Sub-Tools
        self.notebook = ttk.Notebook(container)
        self.notebook.pack(fill="both", expand=True)

        # Tab A: Duplicate Finder
        self.tab_duplicates = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(self.tab_duplicates, text=" 👯 Exact Duplicate Finder ")
        self._build_duplicates_tab()

        # Tab B: Stale & Empty Cleanup
        self.tab_stale = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(self.tab_stale, text=" 🧹 Temp, Junk & Empty Folders ")
        self._build_stale_tab()

    def _build_duplicates_tab(self):
        ctrls = ttk.Frame(self.tab_duplicates)
        ctrls.pack(fill="x", pady=(0, 8))

        ttk.Label(ctrls, text="Scan Mode:").pack(side="left", padx=(0, 4))
        self.combo_mode = ttk.Combobox(
            ctrls,
            textvariable=self.dup_mode_var,
            values=["Exact Byte Duplicates", "Similar Documents (.pdf, .docx, .txt)"],
            state="readonly",
            width=28,
        )
        self.combo_mode.pack(side="left", padx=(0, 10))
        self.combo_mode.bind("<<ComboboxSelected>>", self._on_mode_changed)

        self.lbl_min_size = ttk.Label(ctrls, text="Min Size (KB):")
        self.lbl_min_size.pack(side="left", padx=(0, 4))
        self.ent_min_size = ttk.Entry(ctrls, textvariable=self.min_dup_size_var, width=6)
        self.ent_min_size.pack(side="left", padx=(0, 14))

        self.btn_find_dups = ttk.Button(ctrls, text="▶ Scan for Exact Duplicates", style="Primary.TButton", command=self._find_duplicates)
        self.btn_find_dups.pack(side="left", padx=(0, 12))

        # Selection strategies
        self.btn_box = ttk.Frame(ctrls)
        self.btn_box.pack(side="right")
        self.btn_keep_newest = ttk.Button(self.btn_box, text="Keep Newest", command=lambda: self._apply_dup_strategy(SelectionStrategy.KEEP_NEWEST))
        self.btn_keep_newest.pack(side="left", padx=3)
        self.btn_keep_oldest = ttk.Button(self.btn_box, text="Keep Oldest", command=lambda: self._apply_dup_strategy(SelectionStrategy.KEEP_OLDEST))
        self.btn_keep_oldest.pack(side="left", padx=3)
        self.btn_clear_dups = ttk.Button(self.btn_box, text="Clear", command=self._clear_dup_selection)
        self.btn_clear_dups.pack(side="left", padx=3)

        # Duplicate table
        tbl_frame = ttk.Frame(self.tab_duplicates)
        tbl_frame.pack(fill="both", expand=True, pady=4)

        cols = ("select", "set_id", "name", "size", "mtime", "path")
        self.tree_dups = ttk.Treeview(tbl_frame, columns=cols, show="headings", height=11)
        self.tree_dups.heading("select", text="Marked")
        self.tree_dups.heading("set_id", text="Set / Pair")
        self.tree_dups.heading("name", text="File Name / Comparison")
        self.tree_dups.heading("size", text="Size / Match %")
        self.tree_dups.heading("mtime", text="Modified / Tier")
        self.tree_dups.heading("path", text="Full Path")

        self.tree_dups.column("select", width=65, anchor="center")
        self.tree_dups.column("set_id", width=80, anchor="center")
        self.tree_dups.column("name", width=260, anchor="w")
        self.tree_dups.column("size", width=120, anchor="center")
        self.tree_dups.column("mtime", width=150, anchor="w")
        self.tree_dups.column("path", width=380, anchor="w")

        vsb = ttk.Scrollbar(tbl_frame, orient="vertical", command=self.tree_dups.yview)
        hsb = ttk.Scrollbar(tbl_frame, orient="horizontal", command=self.tree_dups.xview)
        self.tree_dups.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree_dups.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        tbl_frame.rowconfigure(0, weight=1)
        tbl_frame.columnconfigure(0, weight=1)

        self.tree_dups.bind("<Double-1>", self._toggle_dup_item)

        # Bottom Action Bar
        act_bar = ttk.Frame(self.tab_duplicates)
        act_bar.pack(fill="x", pady=(8, 0))
        self.lbl_dup_summary = ttk.Label(act_bar, text="0 duplicate sets found.", font=("Segoe UI", 9, "bold"))
        self.lbl_dup_summary.pack(side="left")

        self.btn_recycle_dups = ttk.Button(
            act_bar, text="🗑 Send Marked Duplicates to Recycle Bin",
            style="Danger.TButton",
            command=self._execute_dup_cleanup, state="disabled"
        )
        self.btn_recycle_dups.pack(side="right")

        self.btn_open_doc_compare = ttk.Button(
            act_bar, text="🔍 Open in Document Compare",
            command=self._open_in_doc_compare,
        )
        self.btn_open_doc_compare.pack(side="right", padx=(0, 8))

    def _build_stale_tab(self):
        opts_box = ttk.LabelFrame(self.tab_stale, text="Cleanup Candidate Categories", style="Card.TLabelframe", padding=10)
        opts_box.pack(fill="x", pady=(0, 8))

        r1 = ttk.Frame(opts_box, style="Surface.TFrame")
        r1.pack(fill="x", pady=2)
        ttk.Checkbutton(r1, text="Temporary & Cache files (.tmp, .bak, Thumbs.db)", variable=self.opt_temp_var).pack(side="left", padx=(0, 16))
        ttk.Checkbutton(r1, text="Empty 0-Byte files", variable=self.opt_empty_files_var).pack(side="left", padx=(0, 16))
        ttk.Checkbutton(r1, text="Empty directories", variable=self.opt_empty_dirs_var).pack(side="left")

        r2 = ttk.Frame(opts_box, style="Surface.TFrame")
        r2.pack(fill="x", pady=4)
        ttk.Checkbutton(r2, text="Old files untouched for more than:", variable=self.opt_old_var).pack(side="left", padx=(0, 4))
        ttk.Entry(r2, textvariable=self.old_days_var, width=5).pack(side="left", padx=(0, 4))
        ttk.Label(r2, text="days").pack(side="left", padx=(0, 20))

        self.btn_scan_stale = ttk.Button(r2, text="▶ Scan for Cleanup Items", style="Primary.TButton", command=self._scan_stale)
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

        self.tree_stale.column("select", width=65, anchor="center")
        self.tree_stale.column("cat", width=120, anchor="w")
        self.tree_stale.column("name", width=200, anchor="w")
        self.tree_stale.column("size", width=90, anchor="e")
        self.tree_stale.column("reason", width=220, anchor="w")
        self.tree_stale.column("path", width=380, anchor="w")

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
        act_bar2.pack(fill="x", pady=(8, 0))
        self.lbl_stale_summary = ttk.Label(act_bar2, text="0 cleanup items found.", font=("Segoe UI", 9, "bold"))
        self.lbl_stale_summary.pack(side="left")

        ttk.Button(act_bar2, text="Select All", command=self._select_all_stale).pack(side="left", padx=10)
        ttk.Button(act_bar2, text="Clear All", command=self._clear_stale_selection).pack(side="left")

        self.btn_recycle_stale = ttk.Button(
            act_bar2, text="🗑 Clean Marked Items (Recycle Bin / Prune Empty Dirs)",
            style="Danger.TButton",
            command=self._execute_stale_cleanup, state="disabled"
        )
        self.btn_recycle_stale.pack(side="right")

    def _browse(self):
        selected = filedialog.askdirectory(initialdir=self.folder_var.get())
        if selected:
            self.folder_var.set(selected)

    def _on_mode_changed(self, event=None):
        mode = self.dup_mode_var.get()
        if "Similar" in mode:
            self.btn_find_dups.config(text="▶ Find Similar Documents")
            self.lbl_min_size.pack_forget()
            self.ent_min_size.pack_forget()
            self.btn_keep_newest.config(state="disabled")
            self.btn_keep_oldest.config(state="disabled")
            self.btn_clear_dups.config(state="disabled")
            self.btn_recycle_dups.config(state="disabled")
        else:
            self.btn_find_dups.config(text="▶ Scan for Exact Duplicates")
            self.lbl_min_size.pack(side="left", padx=(0, 4), before=self.btn_find_dups)
            self.ent_min_size.pack(side="left", padx=(0, 14), before=self.btn_find_dups)
            self.btn_keep_newest.config(state="normal")
            self.btn_keep_oldest.config(state="normal")
            self.btn_clear_dups.config(state="normal")
            self._update_dup_action_btn()

    # --- Background Duplicate Scanner ---
    def _find_duplicates(self):
        target = self.folder_var.get().strip()
        if not target or not Path(target).is_dir():
            messagebox.showerror("Invalid Directory", "Please select an existing directory.")
            return

        mode = self.dup_mode_var.get()
        if "Similar" in mode:
            self.btn_find_dups.config(state="disabled")
            self.progress_bar.start(10)
            self.status_var.set("Scanning for similar documents (PDF, DOCX, TXT) in background...")

            def _sim_task(cancel_event, queue):
                return self.service.find_similar_documents(target, cancel_event=cancel_event)

            self.worker.start(
                target=_sim_task,
                on_complete=self._on_similar_docs_found,
                on_error=self._on_duplicates_error,
                thread_name="OrganixSimDocWorker",
            )
            return

        try:
            min_kb = int(self.min_dup_size_var.get().strip())
        except ValueError:
            min_kb = 1

        self.btn_find_dups.config(state="disabled")
        self.progress_bar.start(10)
        self.status_var.set("Scanning for duplicates (3-stage size & hash verification in background)...")

        def _task(cancel_event, queue):
            return self.service.find_duplicates(target, min_size_bytes=min_kb * 1024, cancel_event=cancel_event)

        self.worker.start(
            target=_task,
            on_complete=self._on_duplicates_found,
            on_error=self._on_duplicates_error,
            thread_name="OrganixDuplicateWorker"
        )

    def _on_similar_docs_found(self, pairs: list[SimilarDocumentPair]):
        self.progress_bar.stop()
        self.btn_find_dups.config(state="normal")
        self.similar_pairs = pairs
        self.duplicate_groups = []
        self.selected_duplicate_paths.clear()
        self.btn_recycle_dups.config(state="disabled")

        for item in self.tree_dups.get_children():
            self.tree_dups.delete(item)

        self.lbl_dup_summary.config(
            text=f"Found {len(pairs)} similar document pair(s) — select a pair and click 'Open in Document Compare'."
        )
        self.status_var.set("⚠️ Similar documents contain differences. Review in Document Compare before modifying.")

        rows = []
        for idx, p in enumerate(pairs, start=1):
            name_str = f"{p.doc_a.name}  ↔  {p.doc_b.name}"
            rows.append(("[ ]", f"Pair {idx}", name_str, p.percentage_display, f"{p.tier.value} (diff {p.char_count_diff}c)", f"{p.doc_a} | {p.doc_b}"))

        chunked_tree_insert(self.tree_dups, rows, chunk_size=50)

    def _on_duplicates_found(self, groups: list[DuplicateGroup]):
        self.progress_bar.stop()
        self.btn_find_dups.config(state="normal")
        self.duplicate_groups = groups
        self.similar_pairs = []
        self.selected_duplicate_paths.clear()

        for item in self.tree_dups.get_children():
            self.tree_dups.delete(item)

        total_dups = sum(g.duplicate_count for g in groups)
        total_recov = sum(g.recoverable_bytes for g in groups)

        self.lbl_dup_summary.config(
            text=f"Found {len(groups)} duplicate sets ({total_dups} redundant files, {format_size(total_recov)} recoverable)"
        )
        self.status_var.set(f"Found {len(groups)} duplicate sets. Double-click to mark files for removal.")

        rows = []
        for g_idx, group in enumerate(groups, start=1):
            for p in group.files:
                sz = p.stat().st_size if p.exists() else group.file_size
                mtime_str = ""
                try:
                    import time
                    mtime_str = time.strftime("%Y-%m-%d %H:%M", time.localtime(p.stat().st_mtime))
                except OSError:
                    pass
                rows.append(("[ ]", f"Set {g_idx}", p.name, format_size(sz), mtime_str, str(p)))

        chunked_tree_insert(self.tree_dups, rows, chunk_size=50)

    def _on_duplicates_error(self, err_msg: str):
        self.progress_bar.stop()
        self.btn_find_dups.config(state="normal")
        self.status_var.set(f"Duplicate scan failed: {err_msg}")
        messagebox.showerror("Scan Error", err_msg)

    def _open_in_doc_compare(self):
        item_id = self.tree_dups.focus()
        if not item_id:
            messagebox.showinfo("Select Item", "Please select a row in the table first.")
            return
        vals = self.tree_dups.item(item_id, "values")
        if not vals:
            return

        path_field = str(vals[5])
        path_a: Optional[Path] = None
        path_b: Optional[Path] = None

        if " | " in path_field:
            parts = path_field.split(" | ")
            path_a = Path(parts[0])
            path_b = Path(parts[1])
        else:
            # Exact duplicate mode: find another file in the same set
            clicked_path = Path(path_field)
            for g in self.duplicate_groups:
                if clicked_path in g.files:
                    other_files = [f for f in g.files if f != clicked_path]
                    if other_files:
                        path_a = clicked_path
                        path_b = other_files[0]
                    break

        if path_a and path_b:
            if self.open_doc_compare_cb:
                self.open_doc_compare_cb(path_a, path_b)
            else:
                top = self.winfo_toplevel()
                if hasattr(top, "app") and hasattr(top.app, "open_document_comparison"):
                    top.app.open_document_comparison(path_a, path_b)
                else:
                    messagebox.showinfo(
                        "Document Compare",
                        f"Document A: {path_a}\nDocument B: {path_b}\n\nPlease switch to the Document Compare workspace.",
                    )
        else:
            messagebox.showwarning("Comparison", "Could not resolve two files to compare for this item.")

    def _toggle_dup_item(self, event):
        item_id = self.tree_dups.focus()
        if not item_id:
            return
        vals = list(self.tree_dups.item(item_id, "values"))
        if not vals:
            return

        path_field = str(vals[5])
        if " | " in path_field:
            # Similar document mode - double click directly opens in compare!
            self._open_in_doc_compare()
            return

        p = Path(path_field)
        if p in self.selected_duplicate_paths:
            self.selected_duplicate_paths.remove(p)
            vals[0] = "[ ]"
        else:
            self.selected_duplicate_paths.add(p)
            vals[0] = "[✔]"

        self.tree_dups.item(item_id, values=vals)
        self._update_dup_action_btn()

    def _apply_dup_strategy(self, strategy: SelectionStrategy):
        if "Similar" in self.dup_mode_var.get():
            return
        from organix.modules.cleanup.duplicates import DuplicateFinder
        marked = DuplicateFinder.auto_mark_duplicates(self.duplicate_groups, strategy)
        self.selected_duplicate_paths = marked

        for item_id in self.tree_dups.get_children():
            vals = list(self.tree_dups.item(item_id, "values"))
            p = Path(vals[5])
            vals[0] = "[✔]" if p in marked else "[ ]"
            self.tree_dups.item(item_id, values=vals)

        self._update_dup_action_btn()

    def _clear_dup_selection(self):
        self.selected_duplicate_paths.clear()
        for item_id in self.tree_dups.get_children():
            vals = list(self.tree_dups.item(item_id, "values"))
            vals[0] = "[ ]"
            self.tree_dups.item(item_id, values=vals)
        self._update_dup_action_btn()

    def _update_dup_action_btn(self):
        if "Similar" in self.dup_mode_var.get():
            self.btn_recycle_dups.config(state="disabled", text="🗑 Send Marked Duplicates to Recycle Bin")
            return
        count = len(self.selected_duplicate_paths)
        if count > 0:
            self.btn_recycle_dups.config(state="normal", text=f"🗑 Send {count} Marked Files to Recycle Bin")
        else:
            self.btn_recycle_dups.config(state="disabled", text="🗑 Send Marked Duplicates to Recycle Bin")

    def _execute_dup_cleanup(self):
        if "Similar" in self.dup_mode_var.get():
            messagebox.showwarning(
                "Safety Guardrail",
                "Similar documents are not exact duplicates and cannot be mass-deleted.\n\n"
                "Please inspect them in Document Compare and manage individual files deliberately."
            )
            return

        if not self.selected_duplicate_paths:
            return

        count = len(self.selected_duplicate_paths)
        confirm = messagebox.askyesno(
            "Confirm Recycle Bin Cleanup",
            f"Send {count} marked duplicate file(s) to the Windows Recycle Bin?\n\n"
            "Safety: Files will be safely recoverable from the Windows Recycle Bin.",
        )
        if not confirm:
            return

        paths_to_trash = list(self.selected_duplicate_paths)
        self.btn_recycle_dups.config(state="disabled")
        self.progress_bar.start(10)
        self.status_var.set(f"Moving {count} duplicates to Recycle Bin in background...")

        def _trash_task(cancel_event, queue):
            return self.service.clean_duplicates(paths_to_trash)

        self.worker.start(
            target=_trash_task,
            on_complete=self._on_dup_cleanup_complete,
            on_error=self._on_duplicates_error,
            thread_name="OrganixDupCleanupWorker",
        )

    def _on_dup_cleanup_complete(self, res):
        self.progress_bar.stop()
        self.selected_duplicate_paths.clear()
        self._update_dup_action_btn()
        messagebox.showinfo("Cleanup Finished", f"Successfully sent {res.trashed_count} duplicate file(s) to the Recycle Bin.")
        self._find_duplicates()

    # --- Background Stale Item Scanner ---
    def _scan_stale(self):
        target = self.folder_var.get().strip()
        if not target or not Path(target).is_dir():
            messagebox.showerror("Invalid Directory", "Please select an existing directory.")
            return

        try:
            days = int(self.old_days_var.get().strip())
        except ValueError:
            days = 90

        self.btn_scan_stale.config(state="disabled")
        self.progress_bar.start(10)
        self.status_var.set("Scanning for cleanup candidates in background...")

        def _task(cancel_event, queue):
            return self.service.find_cleanup_candidates(
                target,
                include_temp=self.opt_temp_var.get(),
                include_empty_files=self.opt_empty_files_var.get(),
                include_empty_dirs=self.opt_empty_dirs_var.get(),
                include_old_files=self.opt_old_var.get(),
                old_threshold_days=days,
            )

        self.worker.start(
            target=_task,
            on_complete=self._on_stale_found,
            on_error=self._on_stale_error,
            thread_name="OrganixStaleScanWorker"
        )

    def _on_stale_found(self, items: list[CleanupItem]):
        self.progress_bar.stop()
        self.btn_scan_stale.config(state="normal")
        self.stale_items = items
        self.selected_stale_paths.clear()

        for it in self.tree_stale.get_children():
            self.tree_stale.delete(it)

        self.lbl_stale_summary.config(text=f"Found {len(items)} cleanup candidate(s).")
        self.status_var.set(f"Found {len(items)} cleanup items. Double-click to mark items for removal.")

        rows = []
        for item in items:
            cat_name = {
                CleanupCategory.TEMP_FILE: "Temp File",
                CleanupCategory.EMPTY_FILE: "Empty File",
                CleanupCategory.EMPTY_DIR: "Empty Folder",
                CleanupCategory.OLD_FILE: "Old / Inactive",
            }.get(item.category, "Junk")
            rows.append(("[ ]", cat_name, item.name, format_size(item.size), item.reason, str(item.path)))

        chunked_tree_insert(self.tree_stale, rows, chunk_size=50)

    def _on_stale_error(self, err_msg: str):
        self.progress_bar.stop()
        self.btn_scan_stale.config(state="normal")
        self.status_var.set(f"Scan failed: {err_msg}")
        messagebox.showerror("Scan Error", err_msg)

    def _toggle_stale_item(self, event):
        item_id = self.tree_stale.focus()
        if not item_id:
            return
        vals = list(self.tree_stale.item(item_id, "values"))
        if not vals:
            return

        p = Path(vals[5])
        if p in self.selected_stale_paths:
            self.selected_stale_paths.remove(p)
            vals[0] = "[ ]"
        else:
            self.selected_stale_paths.add(p)
            vals[0] = "[✔]"

        self.tree_stale.item(item_id, values=vals)
        self._update_stale_action_btn()

    def _select_all_stale(self):
        self.selected_stale_paths = {item.path for item in self.stale_items}
        for item_id in self.tree_stale.get_children():
            vals = list(self.tree_stale.item(item_id, "values"))
            vals[0] = "[✔]"
            self.tree_stale.item(item_id, values=vals)
        self._update_stale_action_btn()

    def _clear_stale_selection(self):
        self.selected_stale_paths.clear()
        for item_id in self.tree_stale.get_children():
            vals = list(self.tree_stale.item(item_id, "values"))
            vals[0] = "[ ]"
            self.tree_stale.item(item_id, values=vals)
        self._update_stale_action_btn()

    def _update_stale_action_btn(self):
        count = len(self.selected_stale_paths)
        if count > 0:
            self.btn_recycle_stale.config(state="normal", text=f"🗑 Clean {count} Marked Items")
        else:
            self.btn_recycle_stale.config(state="disabled", text="🗑 Clean Marked Items")

    def _execute_stale_cleanup(self):
        if not self.selected_stale_paths:
            return

        count = len(self.selected_stale_paths)
        confirm = messagebox.askyesno(
            "Confirm Cleanup",
            f"Process {count} item(s)?\nFiles will be routed to the Windows Recycle Bin.\nEmpty directories will be removed.",
        )
        if not confirm:
            return

        selected_items = [it for it in self.stale_items if it.path in self.selected_stale_paths]
        self.btn_recycle_stale.config(state="disabled")
        self.progress_bar.start(10)
        self.status_var.set(f"Cleaning {count} items in background...")

        def _exec_task(cancel_event, queue):
            return self.service.execute_cleanup(selected_items)

        self.worker.start(
            target=_exec_task,
            on_complete=self._on_stale_cleanup_complete,
            on_error=self._on_stale_error,
            thread_name="OrganixStaleCleanupWorker"
        )

    def _on_stale_cleanup_complete(self, summary):
        self.progress_bar.stop()
        self.selected_stale_paths.clear()
        self._update_stale_action_btn()
        messagebox.showinfo("Cleanup Finished", f"Successfully trashed {summary.trashed_files_count} file(s) and pruned {summary.pruned_dirs_count} empty folder(s).")
        self._scan_stale()
