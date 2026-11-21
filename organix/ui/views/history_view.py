"""
Operation History, Undo & Quarantine Vault View Panel.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Optional

from organix.core.history_db import HistoryDatabase
from organix.core.quarantine import QuarantineManager
from organix.core.taxonomy import format_size
from organix.core.undo import UndoManager


class HistoryView(ttk.Frame):
    """
    View Panel providing:
    - Persistent SQLite operation ledger inspection
    - One-click reversible batch undo
    - Quarantine vault inspection and file restoration / trash
    """

    def __init__(
        self,
        parent: ttk.Widget,
        db: Optional[HistoryDatabase] = None,
        undo_mgr: Optional[UndoManager] = None,
        quarantine_mgr: Optional[QuarantineManager] = None,
    ):
        super().__init__(parent)
        self.db = db or HistoryDatabase()
        self.undo_mgr = undo_mgr or UndoManager(self.db)
        self.quarantine_mgr = quarantine_mgr or QuarantineManager(db=self.db)

        self._build_ui()
        self.refresh_all()

    def _build_ui(self):
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill="both", expand=True)

        # 1. Section: Operation History Ledger
        hist_header = ttk.Frame(outer)
        hist_header.pack(fill="x", pady=(0, 4))
        ttk.Label(
            hist_header,
            text="Operation History & Undo Ledger",
            font=("Segoe UI", 13, "bold"),
            foreground="#1A237E"
        ).pack(side="left")

        btn_bar = ttk.Frame(hist_header)
        btn_bar.pack(side="right")
        ttk.Button(btn_bar, text="Refresh", command=self.refresh_history).pack(side="left", padx=4)
        self.btn_undo = ttk.Button(
            btn_bar, text="↺ Undo Selected Batch",
            command=self._undo_batch, style="Accent.TButton"
        )
        self.btn_undo.pack(side="left", padx=4)

        hist_frame = ttk.Frame(outer)
        hist_frame.pack(fill="both", expand=True, pady=(2, 10))

        cols = ("batch_id", "module", "desc", "count", "date", "status")
        self.tree_history = ttk.Treeview(hist_frame, columns=cols, show="headings", height=8)
        self.tree_history.heading("batch_id", text="Batch ID")
        self.tree_history.heading("module", text="Module")
        self.tree_history.heading("desc", text="Description")
        self.tree_history.heading("count", text="Files")
        self.tree_history.heading("date", text="Created At")
        self.tree_history.heading("status", text="Status")

        self.tree_history.column("batch_id", width=140, anchor="w")
        self.tree_history.column("module", width=100, anchor="w")
        self.tree_history.column("desc", width=340, anchor="w")
        self.tree_history.column("count", width=65, anchor="center")
        self.tree_history.column("date", width=170, anchor="w")
        self.tree_history.column("status", width=130, anchor="center")

        self._attach_scrollbars(hist_frame, self.tree_history)

        # 2. Section: Quarantine Vault
        q_header = ttk.Frame(outer)
        q_header.pack(fill="x", pady=(8, 4))
        ttk.Label(
            q_header,
            text="Quarantine Vault & File Restoration",
            font=("Segoe UI", 13, "bold"),
            foreground="#1A237E"
        ).pack(side="left")

        q_btn_bar = ttk.Frame(q_header)
        q_btn_bar.pack(side="right")
        ttk.Button(q_btn_bar, text="Refresh Vault", command=self.refresh_quarantine).pack(side="left", padx=4)
        ttk.Button(
            q_btn_bar, text="Restore to Original Path",
            command=self._restore_quarantined
        ).pack(side="left", padx=4)
        ttk.Button(
            q_btn_bar, text="Send to Recycle Bin",
            command=self._trash_quarantined
        ).pack(side="left", padx=4)

        q_frame = ttk.Frame(outer)
        q_frame.pack(fill="both", expand=True, pady=(2, 4))

        q_cols = ("qid", "filename", "orig_dir", "size", "date", "reason")
        self.tree_quarantine = ttk.Treeview(q_frame, columns=q_cols, show="headings", height=6)
        self.tree_quarantine.heading("qid", text="ID")
        self.tree_quarantine.heading("filename", text="File Name")
        self.tree_quarantine.heading("orig_dir", text="Original Location")
        self.tree_quarantine.heading("size", text="Size")
        self.tree_quarantine.heading("date", text="Quarantined Date")
        self.tree_quarantine.heading("reason", text="Reason / Note")

        self.tree_quarantine.column("qid", width=120, anchor="w")
        self.tree_quarantine.column("filename", width=180, anchor="w")
        self.tree_quarantine.column("orig_dir", width=340, anchor="w")
        self.tree_quarantine.column("size", width=90, anchor="e")
        self.tree_quarantine.column("date", width=160, anchor="w")
        self.tree_quarantine.column("reason", width=150, anchor="w")

        self._attach_scrollbars(q_frame, self.tree_quarantine)

    def _attach_scrollbars(self, parent: ttk.Frame, tree: ttk.Treeview):
        vsb = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(parent, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        parent.rowconfigure(0, weight=1)
        parent.columnconfigure(0, weight=1)

    def refresh_all(self):
        self.refresh_history()
        self.refresh_quarantine()

    def refresh_history(self):
        for item in self.tree_history.get_children():
            self.tree_history.delete(item)

        batches = self.db.get_recent_batches(limit=60)
        for b in batches:
            self.tree_history.insert(
                "", "end",
                values=(
                    b["batch_id"],
                    b["module_name"],
                    b["description"] or "—",
                    b["action_count"],
                    b["created_at"][:19].replace("T", " "),
                    b["status"]
                )
            )

    def refresh_quarantine(self):
        for item in self.tree_quarantine.get_children():
            self.tree_quarantine.delete(item)

        records = self.quarantine_mgr.list_active()
        for r in records:
            self.tree_quarantine.insert(
                "", "end",
                values=(
                    r.quarantine_id,
                    r.original_path.name,
                    str(r.original_path.parent),
                    format_size(r.file_size),
                    r.quarantined_at[:19].replace("T", " ") if r.quarantined_at else "—",
                    r.reason or "Manual quarantine"
                )
            )

    def _undo_batch(self):
        selected = self.tree_history.selection()
        if not selected:
            messagebox.showinfo("Select Batch", "Please select a batch from the history table to undo.")
            return

        values = self.tree_history.item(selected[0], "values")
        batch_id = values[0]
        current_status = values[5]

        if current_status == "ROLLED_BACK":
            messagebox.showinfo("Already Undone", f"Batch '{batch_id}' has already been rolled back.")
            return

        confirm = messagebox.askyesno(
            "Confirm Undo",
            f"Are you sure you want to undo Batch:\n\n{batch_id} ({values[1]})\n\n"
            f"This will reverse {values[3]} file operations. Files will be returned to their previous locations."
        )
        if not confirm:
            return

        res = self.undo_mgr.rollback_batch(batch_id)
        self.refresh_history()

        if res.is_fully_restored:
            messagebox.showinfo("Undo Complete", f"Successfully reversed all {res.restored_count} file actions.")
        elif res.restored_count > 0:
            err_details = "\n".join(f"- {it.source.name}: {it.error}" for it in res.items if not it.success)
            messagebox.showwarning(
                "Partial Undo",
                f"Reversed {res.restored_count} actions, but {res.failed_count} actions could not be reversed:\n\n{err_details}"
            )
        else:
            messagebox.showerror("Undo Failed", "Could not reverse batch. Destination files may have moved or been deleted.")

    def _restore_quarantined(self):
        selected = self.tree_quarantine.selection()
        if not selected:
            messagebox.showinfo("Select Item", "Please select an item from the quarantine vault to restore.")
            return

        qid = self.tree_quarantine.item(selected[0], "values")[0]
        try:
            restored_path = self.quarantine_mgr.restore_file(qid)
            messagebox.showinfo("Restored", f"Successfully restored file to:\n{restored_path}")
            self.refresh_quarantine()
        except Exception as exc:
            messagebox.showerror("Restore Failed", str(exc))

    def _trash_quarantined(self):
        selected = self.tree_quarantine.selection()
        if not selected:
            messagebox.showinfo("Select Item", "Please select an item from the quarantine vault to delete.")
            return

        qid = self.tree_quarantine.item(selected[0], "values")[0]
        fname = self.tree_quarantine.item(selected[0], "values")[1]

        confirm = messagebox.askyesno(
            "Send to Recycle Bin",
            f"Send quarantined file '{fname}' to the Windows Recycle Bin?"
        )
        if not confirm:
            return

        success = self.quarantine_mgr.delete_quarantined(qid)
        if success:
            messagebox.showinfo("Deleted", f"'{fname}' was safely moved to the Windows Recycle Bin.")
            self.refresh_quarantine()
        else:
            messagebox.showerror("Delete Failed", "Could not send file to Recycle Bin.")
