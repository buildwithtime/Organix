"""
Modern File Search & Filtering View Panel.
Thread-safe background multi-attribute search with chunked result loading and cooperative cancellation.
"""

from __future__ import annotations

import os
import subprocess
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from organix.core.file_ops import trash_file
from organix.core.quarantine import QuarantineManager
from organix.modules.search.service import SearchEngine, SearchQuery, SearchResultItem
from organix.ui.worker import AsyncWorker, chunked_tree_insert


class SearchView(ttk.Frame):
    """
    Local File Search & Query Workspace.
    Provides responsive search across regex patterns, sizes, dates, and taxonomies.
    """

    def __init__(self, parent: ttk.Widget, quarantine_mgr: Optional[QuarantineManager] = None):
        super().__init__(parent)
        self.quarantine_mgr = quarantine_mgr or QuarantineManager()
        self.worker = AsyncWorker(self)

        self.folder_var = tk.StringVar(value=os.getcwd())
        self.query_var = tk.StringVar()
        self.regex_var = tk.BooleanVar(value=False)
        self.case_var = tk.BooleanVar(value=False)

        self.category_var = tk.StringVar(value="All Categories")
        self.size_filter_var = tk.StringVar(value="Any Size")
        self.date_filter_var = tk.StringVar(value="Any Time")
        self.ext_filter_var = tk.StringVar()

        self.status_var = tk.StringVar(value="Enter search terms and click 'Search'.")
        self.results: list[SearchResultItem] = []

        self._build_ui()

    def _build_ui(self):
        container = ttk.Frame(self, padding=16)
        container.pack(fill="both", expand=True)

        # 1. Header
        header = ttk.Frame(container)
        header.pack(fill="x", pady=(0, 12))
        ttk.Label(header, text="File Search & Filtering", style="PageTitle.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Instant multi-attribute file discovery with regex patterns, file sizes, and date ranges",
            style="PageSubtitle.TLabel"
        ).pack(anchor="w", pady=(2, 0))

        # 2. Search Criteria Card
        card = ttk.LabelFrame(container, text="Search Scope & Criteria", style="Card.TLabelframe", padding=12)
        card.pack(fill="x", pady=(0, 10))

        # Row 1: Folder
        r1 = ttk.Frame(card, style="Surface.TFrame")
        r1.pack(fill="x", pady=(0, 8))
        ttk.Label(r1, text="Search in:", style="CardTitle.TLabel", width=12).pack(side="left")
        ttk.Entry(r1, textvariable=self.folder_var, font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(r1, text="Browse...", command=self._browse).pack(side="left")

        # Row 2: Query String
        r2 = ttk.Frame(card, style="Surface.TFrame")
        r2.pack(fill="x", pady=(0, 8))
        ttk.Label(r2, text="Filename:", style="CardTitle.TLabel", width=12).pack(side="left")
        entry_query = ttk.Entry(r2, textvariable=self.query_var, font=("Segoe UI", 9))
        entry_query.pack(side="left", fill="x", expand=True, padx=(0, 8))
        entry_query.bind("<Return>", lambda e: self._start_search())

        ttk.Checkbutton(r2, text="Regex", variable=self.regex_var).pack(side="left", padx=4)
        ttk.Checkbutton(r2, text="Match Case", variable=self.case_var).pack(side="left", padx=(4, 12))

        self.btn_search = ttk.Button(r2, text="🔍 Search", style="Primary.TButton", command=self._start_search)
        self.btn_search.pack(side="left", padx=(0, 8))

        self.btn_cancel = ttk.Button(r2, text="⏹ Cancel", command=self._cancel_search, state="disabled")
        self.btn_cancel.pack(side="left")

        # Row 3: Dimensions Filter
        r3 = ttk.Frame(card, style="Surface.TFrame")
        r3.pack(fill="x")

        ttk.Label(r3, text="Category:").pack(side="left", padx=(0, 4))
        cats = ["All Categories", "Images", "Videos", "Audio", "Documents", "Archives", "Code & Data", "Executables", "System & Temp", "Other"]
        ttk.Combobox(r3, textvariable=self.category_var, values=cats, state="readonly", width=14).pack(side="left", padx=(0, 12))

        ttk.Label(r3, text="Size:").pack(side="left", padx=(0, 4))
        sizes = ["Any Size", "< 1 MB", "1 MB - 50 MB", "50 MB - 500 MB", "> 500 MB"]
        ttk.Combobox(r3, textvariable=self.size_filter_var, values=sizes, state="readonly", width=14).pack(side="left", padx=(0, 12))

        ttk.Label(r3, text="Modified:").pack(side="left", padx=(0, 4))
        dates = ["Any Time", "Past 24 Hours", "Past 7 Days", "Past 30 Days", "Past 1 Year"]
        ttk.Combobox(r3, textvariable=self.date_filter_var, values=dates, state="readonly", width=13).pack(side="left", padx=(0, 12))

        ttk.Label(r3, text="Exts:").pack(side="left", padx=(0, 4))
        ttk.Entry(r3, textvariable=self.ext_filter_var, width=12).pack(side="left")
        ttk.Label(r3, text="(e.g. pdf, docx)", style="Muted.TLabel").pack(side="left", padx=4)

        # 3. Progress bar & status
        self.progress_bar = ttk.Progressbar(container, mode="indeterminate")
        self.progress_bar.pack(fill="x", pady=(0, 4))
        self.lbl_status = ttk.Label(container, textvariable=self.status_var, style="PageSubtitle.TLabel")
        self.lbl_status.pack(anchor="w", pady=(0, 8))

        # 4. Results Table
        tbl_card = ttk.LabelFrame(container, text="Search Matches", style="Card.TLabelframe", padding=10)
        tbl_card.pack(fill="both", expand=True)

        cols = ("name", "size", "category", "ext", "mtime", "folder")
        self.table = ttk.Treeview(tbl_card, columns=cols, show="headings", height=12)
        self.table.heading("name", text="File Name")
        self.table.heading("size", text="Size")
        self.table.heading("category", text="Category")
        self.table.heading("ext", text="Type")
        self.table.heading("mtime", text="Last Modified")
        self.table.heading("folder", text="Folder")

        self.table.column("name", width=250, anchor="w")
        self.table.column("size", width=100, anchor="e")
        self.table.column("category", width=120, anchor="w")
        self.table.column("ext", width=70, anchor="center")
        self.table.column("mtime", width=140, anchor="w")
        self.table.column("folder", width=360, anchor="w")

        vsb = ttk.Scrollbar(tbl_card, orient="vertical", command=self.table.yview)
        hsb = ttk.Scrollbar(tbl_card, orient="horizontal", command=self.table.xview)
        self.table.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.table.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        tbl_card.rowconfigure(0, weight=1)
        tbl_card.columnconfigure(0, weight=1)

        # Context action bar
        act_row = ttk.Frame(tbl_card, style="Surface.TFrame")
        act_row.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))

        ttk.Button(act_row, text="📂 Reveal in File Explorer", command=self._open_in_explorer).pack(side="left", padx=(0, 6))
        ttk.Button(act_row, text="🛡 Move to Quarantine", command=self._quarantine_selected).pack(side="left", padx=(0, 6))
        ttk.Button(act_row, text="🗑 Send to Recycle Bin", style="Danger.TButton", command=self._trash_selected).pack(side="left")

    def _browse(self):
        selected = filedialog.askdirectory(initialdir=self.folder_var.get())
        if selected:
            self.folder_var.set(selected)

    def _build_query(self) -> SearchQuery:
        q = SearchQuery(
            query=self.query_var.get().strip(),
            use_regex=self.regex_var.get(),
            case_sensitive=self.case_var.get(),
        )

        cat = self.category_var.get()
        if cat != "All Categories":
            q.category = cat

        raw_exts = self.ext_filter_var.get().strip()
        if raw_exts:
            parts = [p.strip().lower() for p in raw_exts.replace(",", " ").split() if p.strip()]
            q.extensions = {p if p.startswith(".") else "." + p for p in parts}

        size_choice = self.size_filter_var.get()
        if size_choice == "< 1 MB":
            q.max_size_bytes = 1024 * 1024
        elif size_choice == "1 MB - 50 MB":
            q.min_size_bytes = 1024 * 1024
            q.max_size_bytes = 50 * 1024 * 1024
        elif size_choice == "50 MB - 500 MB":
            q.min_size_bytes = 50 * 1024 * 1024
            q.max_size_bytes = 500 * 1024 * 1024
        elif size_choice == "> 500 MB":
            q.min_size_bytes = 500 * 1024 * 1024

        date_choice = self.date_filter_var.get()
        now = time.time()
        if date_choice == "Past 24 Hours":
            q.modified_after = now - 86400
        elif date_choice == "Past 7 Days":
            q.modified_after = now - (7 * 86400)
        elif date_choice == "Past 30 Days":
            q.modified_after = now - (30 * 86400)
        elif date_choice == "Past 1 Year":
            q.modified_after = now - (365 * 86400)

        return q

    def _start_search(self):
        target = self.folder_var.get().strip()
        if not target or not Path(target).is_dir():
            messagebox.showerror("Invalid Directory", "Please select a valid directory.")
            return

        query = self._build_query()
        self.btn_search.config(state="disabled")
        self.btn_cancel.config(state="normal")
        self.progress_bar.start(10)
        self.status_var.set("Searching files in background...")

        for item in self.table.get_children():
            self.table.delete(item)

        def _search_task(cancel_event, queue):
            return SearchEngine.search_directory(target, query, max_results=2000)

        self.worker.start(
            target=_search_task,
            on_complete=self._on_search_complete,
            on_error=self._on_search_error,
            on_cancelled=self._on_search_cancelled,
            thread_name="OrganixSearchWorker"
        )

    def _on_search_complete(self, results: list[SearchResultItem]):
        self.progress_bar.stop()
        self.btn_search.config(state="normal")
        self.btn_cancel.config(state="disabled")
        self.results = results

        rows = [
            (r.name, r.formatted_size, r.category, r.extension, r.formatted_mtime, str(r.path.parent))
            for r in results
        ]
        chunked_tree_insert(self.table, rows, chunk_size=50)
        self.status_var.set(f"Search complete. Found {len(results)} matching files.")

    def _on_search_cancelled(self):
        self.progress_bar.stop()
        self.btn_search.config(state="normal")
        self.btn_cancel.config(state="disabled")
        self.status_var.set("Search cancelled by user.")

    def _on_search_error(self, err_msg: str):
        self.progress_bar.stop()
        self.btn_search.config(state="normal")
        self.btn_cancel.config(state="disabled")
        self.status_var.set(f"Search error: {err_msg}")
        messagebox.showerror("Search Error", err_msg)

    def _cancel_search(self):
        self.worker.cancel()
        self.btn_cancel.config(state="disabled")
        self.status_var.set("Cancelling search...")

    def _get_selected_path(self) -> Optional[Path]:
        focused = self.table.focus()
        if focused:
            vals = self.table.item(focused, "values")
            if vals and len(vals) >= 6:
                return Path(vals[5]) / vals[0]
        return None

    def _open_in_explorer(self):
        p = self._get_selected_path()
        if not p or not p.exists():
            messagebox.showinfo("Select File", "Please select a file from the table.")
            return

        try:
            subprocess.run(["explorer", f"/select,{str(p.resolve())}"], check=False)
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def _trash_selected(self):
        p = self._get_selected_path()
        if not p or not p.exists():
            messagebox.showinfo("Select File", "Please select a file from the table.")
            return

        if not messagebox.askyesno("Send to Recycle Bin", f"Send '{p.name}' to the Windows Recycle Bin?"):
            return

        res = trash_file(p)
        if res.success:
            messagebox.showinfo("Item Trashed", f"Sent '{p.name}' to the Recycle Bin.")
            self._start_search()
        else:
            messagebox.showerror("Trash Failed", f"Failed to trash file:\n{res.error}")

    def _quarantine_selected(self):
        p = self._get_selected_path()
        if not p or not p.exists():
            messagebox.showinfo("Select File", "Please select a file from the table.")
            return

        if not messagebox.askyesno("Quarantine File", f"Safely isolate '{p.name}' into the Quarantine Vault?"):
            return

        try:
            entry = self.quarantine_mgr.quarantine_file(p, reason="Manual user quarantine from search")
            messagebox.showinfo("File Quarantined", f"File safely quarantined.\nVault ID: {entry.quarantine_id}")
            self._start_search()
        except Exception as exc:
            messagebox.showerror("Quarantine Error", str(exc))
