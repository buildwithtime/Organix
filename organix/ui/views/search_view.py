"""
File Search & Indexing View Panel.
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


class SearchView(ttk.Frame):
    """
    Local File Search & Query Workspace.
    """

    def __init__(self, parent: ttk.Widget, quarantine_mgr: Optional[QuarantineManager] = None):
        super().__init__(parent)
        self.quarantine_mgr = quarantine_mgr or QuarantineManager()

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
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill="both", expand=True)

        # 1. Header
        ttk.Label(
            outer,
            text="File Search & Filtering — Instant Multi-Attribute Discovery",
            font=("Segoe UI", 14, "bold"),
            foreground="#1A237E"
        ).pack(anchor="w", pady=(0, 6))

        # 2. Search Controls Card
        card = ttk.LabelFrame(outer, text="Search Scope & Criteria", padding=10)
        card.pack(fill="x", pady=4)

        # Row 1: Folder
        r1 = ttk.Frame(card)
        r1.pack(fill="x", pady=(0, 6))
        ttk.Label(r1, text="Search in:", width=10).pack(side="left")
        ttk.Entry(r1, textvariable=self.folder_var).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(r1, text="Browse...", command=self._browse).pack(side="left")

        # Row 2: Text Search
        r2 = ttk.Frame(card)
        r2.pack(fill="x", pady=(0, 6))
        ttk.Label(r2, text="Filename:", width=10).pack(side="left")
        entry_query = ttk.Entry(r2, textvariable=self.query_var)
        entry_query.pack(side="left", fill="x", expand=True, padx=(0, 8))
        entry_query.bind("<Return>", lambda e: self._start_search())

        ttk.Checkbutton(r2, text="Use Regex", variable=self.regex_var).pack(side="left", padx=4)
        ttk.Checkbutton(r2, text="Match Case", variable=self.case_var).pack(side="left", padx=4)

        self.btn_search = ttk.Button(r2, text="🔍 Search", command=self._start_search)
        self.btn_search.pack(side="left", padx=(8, 0))

        # Row 3: Filter Attributes
        r3 = ttk.Frame(card)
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
        ttk.Label(r3, text="(e.g. pdf, docx)", font=("Segoe UI", 8), foreground="#666666").pack(side="left", padx=4)

        # 3. Results Table
        table_frame = ttk.Frame(outer)
        table_frame.pack(fill="both", expand=True, pady=6)

        cols = ("name", "size", "cat", "ext", "date", "dir")
        self.table = ttk.Treeview(table_frame, columns=cols, show="headings", height=12)
        self.table.heading("name", text="Filename")
        self.table.heading("size", text="Size")
        self.table.heading("cat", text="Category")
        self.table.heading("ext", text="Ext")
        self.table.heading("date", text="Modified Date")
        self.table.heading("dir", text="Directory Path")

        self.table.column("name", width=260, anchor="w")
        self.table.column("size", width=90, anchor="e")
        self.table.column("cat", width=120, anchor="w")
        self.table.column("ext", width=65, anchor="center")
        self.table.column("date", width=150, anchor="w")
        self.table.column("dir", width=380, anchor="w")

        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.table.yview)
        hsb = ttk.Scrollbar(table_frame, orient="horizontal", command=self.table.xview)
        self.table.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.table.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        # 4. Context Actions Bar
        act_bar = ttk.Frame(outer)
        act_bar.pack(fill="x", pady=(2, 4))

        self.btn_open = ttk.Button(act_bar, text="📂 Open in Windows Explorer", command=self._open_in_explorer)
        self.btn_open.pack(side="left", padx=(0, 6))

        self.btn_trash = ttk.Button(act_bar, text="🗑 Send to Recycle Bin", command=self._trash_selected)
        self.btn_trash.pack(side="left", padx=(0, 6))

        self.btn_quarantine = ttk.Button(act_bar, text="🛡 Quarantine File", command=self._quarantine_selected)
        self.btn_quarantine.pack(side="left")

        # 5. Status Label
        ttk.Label(outer, textvariable=self.status_var, font=("Segoe UI", 9)).pack(anchor="w")

    def _browse(self):
        selected = filedialog.askdirectory(initialdir=self.folder_var.get())
        if selected:
            self.folder_var.set(selected)

    def _build_query(self) -> SearchQuery:
        q = SearchQuery(
            text=self.query_var.get().strip(),
            use_regex=self.regex_var.get(),
            case_sensitive=self.case_var.get(),
        )

        cat = self.category_var.get()
        if cat != "All Categories":
            q.categories = {cat}

        raw_ext = self.ext_filter_var.get().strip()
        if raw_ext:
            from organix.modules.organizer.rules import parse_extensions_filter
            q.extensions = parse_extensions_filter(raw_ext)

        # Size mapping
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

        # Date mapping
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
        self.status_var.set("Searching files...")
        self.btn_search.config(state="disabled")
        self.update_idletasks()

        for item in self.table.get_children():
            self.table.delete(item)

        start_time = time.perf_counter()
        results = SearchEngine.search_directory(target, query, max_results=1000)
        elapsed = round(time.perf_counter() - start_time, 3)

        self.results = results
        for r in results:
            self.table.insert(
                "", "end",
                iid=str(r.path),
                values=(r.name, r.formatted_size, r.category, r.extension, r.formatted_mtime, str(r.path.parent))
            )

        self.status_var.set(f"Search complete in {elapsed}s. Found {len(results)} matching files.")
        self.btn_search.config(state="normal")

    def _get_selected_path(self) -> Optional[Path]:
        focused = self.table.focus()
        if focused:
            return Path(focused)
        return None

    def _open_in_explorer(self):
        p = self._get_selected_path()
        if not p or not p.exists():
            messagebox.showinfo("Select File", "Please select a file from the search results table.")
            return

        # Windows Explorer /select
        try:
            subprocess.run(["explorer", f"/select,{str(p.resolve())}"], check=False)
        except Exception as exc:
            messagebox.showerror("Error Opening Explorer", str(exc))

    def _trash_selected(self):
        p = self._get_selected_path()
        if not p or not p.exists():
            messagebox.showinfo("Select File", "Please select a file from the table.")
            return

        confirm = messagebox.askyesno(
            "Send to Recycle Bin",
            f"Send '{p.name}' to the Windows Recycle Bin?"
        )
        if not confirm:
            return

        res = trash_file(p)
        if res.success:
            messagebox.showinfo("Recycled", f"'{p.name}' was sent to the Recycle Bin.")
            self._start_search()
        else:
            messagebox.showerror("Error", res.error)

    def _quarantine_selected(self):
        p = self._get_selected_path()
        if not p or not p.exists():
            messagebox.showinfo("Select File", "Please select a file from the table.")
            return

        confirm = messagebox.askyesno(
            "Quarantine File",
            f"Move '{p.name}' into the Quarantine Vault?"
        )
        if not confirm:
            return

        try:
            self.quarantine_mgr.quarantine_file(p, reason="Manual search quarantine")
            messagebox.showinfo("Quarantined", f"'{p.name}' moved to quarantine vault.")
            self._start_search()
        except Exception as exc:
            messagebox.showerror("Quarantine Error", str(exc))
