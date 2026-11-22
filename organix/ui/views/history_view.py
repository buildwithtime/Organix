"""
Modern Operation History, Undo & Quarantine Vault View Panel.
Thread-safe background transaction retrieval and reversible undo execution.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Optional

from organix.core.history_db import HistoryDatabase
from organix.core.quarantine import QuarantineManager
from organix.core.taxonomy import format_size
from organix.core.undo import UndoManager
from organix.ui.worker import AsyncWorker, chunked_tree_insert


class HistoryView(ttk.Frame):
    """
    Operation History & Quarantine Vault Workspace.
    Provides non-blocking transaction auditing and reversible batch rollback.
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
        self.worker = AsyncWorker(self)

        self.status_var = tk.StringVar(value="Ready.")

        self._build_ui()
        # Schedule initial refresh on idle so UI instantiates instantly without database blocking
        self.after(50, self.refresh_all)

    def _build_ui(self):
        container = ttk.Frame(self, padding=16)
        container.pack(fill="both", expand=True)

        # 1. Header
        header = ttk.Frame(container)
        header.pack(fill="x", pady=(0, 12))
        ttk.Label(header, text="Operation History & Quarantine Vault", style="PageTitle.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="ACID-logged transaction history, one-click reversible batch undo, and quarantine vault",
            style="PageSubtitle.TLabel"
        ).pack(anchor="w", pady=(2, 0))

        # 2. Section: Operation History Ledger
        card_hist = ttk.LabelFrame(container, text="Audit History & Undo Ledger", style="Card.TLabelframe", padding=12)
        card_hist.pack(fill="both", expand=True, pady=(0, 10))

        btn_bar = ttk.Frame(card_hist, style="Surface.TFrame")
        btn_bar.pack(fill="x", pady=(0, 6))

        ttk.Button(btn_bar, text="🔄 Refresh History", command=self.refresh_history).pack(side="left", padx=(0, 6))
        self.btn_undo = ttk.Button(btn_bar, text="↺ Undo Selected Batch", style="Primary.TButton", command=self._undo_batch)
        self.btn_undo.pack(side="left")

        # Table
        tbl_frame1 = ttk.Frame(card_hist, style="Surface.TFrame")
        tbl_frame1.pack(fill="both", expand=True)

        cols = ("batch_id", "module", "desc", "count", "date", "status")
        self.tree_history = ttk.Treeview(tbl_frame1, columns=cols, show="headings", height=7)
        self.tree_history.heading("batch_id", text="Batch ID")
        self.tree_history.heading("module", text="Module")
        self.tree_history.heading("desc", text="Description")
        self.tree_history.heading("count", text="Files")
        self.tree_history.heading("date", text="Created At")
        self.tree_history.heading("status", text="Status")

        self.tree_history.column("batch_id", width=140, anchor="w")
        self.tree_history.column("module", width=100, anchor="w")
        self.tree_history.column("desc", width=360, anchor="w")
        self.tree_history.column("count", width=65, anchor="center")
        self.tree_history.column("date", width=160, anchor="w")
        self.tree_history.column("status", width=120, anchor="center")

        vsb1 = ttk.Scrollbar(tbl_frame1, orient="vertical", command=self.tree_history.yview)
        self.tree_history.configure(yscrollcommand=vsb1.set)
        self.tree_history.pack(side="left", fill="both", expand=True)
        vsb1.pack(side="right", fill="y")

        # 3. Section: Quarantine Vault
        card_quar = ttk.LabelFrame(container, text="Quarantine Vault (Isolated Files)", style="Card.TLabelframe", padding=12)
        card_quar.pack(fill="both", expand=True)

        q_btn_bar = ttk.Frame(card_quar, style="Surface.TFrame")
        q_btn_bar.pack(fill="x", pady=(0, 6))

        ttk.Button(q_btn_bar, text="🔄 Refresh Vault", command=self.refresh_quarantine).pack(side="left", padx=(0, 6))
        ttk.Button(q_btn_bar, text="♻️ Restore Selected File", command=self._restore_quarantined).pack(side="left", padx=(0, 6))
        ttk.Button(q_btn_bar, text="🗑 Send Vault to Recycle Bin", style="Danger.TButton", command=self._trash_quarantined).pack(side="left")

        tbl_frame2 = ttk.Frame(card_quar, style="Surface.TFrame")
        tbl_frame2.pack(fill="both", expand=True)

        q_cols = ("qid", "filename", "size", "orig_path", "date", "sha256")
        self.tree_quar = ttk.Treeview(tbl_frame2, columns=q_cols, show="headings", height=6)
        self.tree_quar.heading("qid", text="Vault ID")
        self.tree_quar.heading("filename", text="File Name")
        self.tree_quar.heading("size", text="Size")
        self.tree_quar.heading("orig_path", text="Original Path")
        self.tree_quar.heading("date", text="Quarantined At")
        self.tree_quar.heading("sha256", text="SHA-256 Hash")

        self.tree_quar.column("qid", width=120, anchor="w")
        self.tree_quar.column("filename", width=180, anchor="w")
        self.tree_quar.column("size", width=90, anchor="e")
        self.tree_quar.column("orig_path", width=340, anchor="w")
        self.tree_quar.column("date", width=150, anchor="w")
        self.tree_quar.column("sha256", width=220, anchor="w")

        vsb2 = ttk.Scrollbar(tbl_frame2, orient="vertical", command=self.tree_quar.yview)
        self.tree_quar.configure(yscrollcommand=vsb2.set)
        self.tree_quar.pack(side="left", fill="both", expand=True)
        vsb2.pack(side="right", fill="y")

    def refresh_all(self):
        self.refresh_history()
        self.refresh_quarantine()

    def refresh_history(self):
        def _task(cancel_event, queue):
            return self.db.list_batches(limit=100)

        def _on_done(batches):
            for it in self.tree_history.get_children():
                self.tree_history.delete(it)
            rows = [
                (b["batch_id"], b["module_name"], b["description"], b["total_actions"], b["created_at"], b["status"])
                for b in batches
            ]
            chunked_tree_insert(self.tree_history, rows, chunk_size=25)

        self.worker.start(target=_task, on_complete=_on_done, thread_name="OrganixHistoryWorker")

    def refresh_quarantine(self):
        def _task(cancel_event, queue):
            return self.quarantine_mgr.list_active()

        def _on_done(entries):
            for it in self.tree_quar.get_children():
                self.tree_quar.delete(it)
            rows = [
                (
                    e.quarantine_id,
                    e.original_path.name,
                    format_size(e.file_size),
                    str(e.original_path.parent),
                    e.quarantined_at,
                    (e.sha256[:16] + "...") if e.sha256 else "—"
                )
                for e in entries
            ]
            chunked_tree_insert(self.tree_quar, rows, chunk_size=25)

        import threading
        def _bg():
            try:
                entries = self.quarantine_mgr.list_active()
                if self.winfo_exists():
                    self.after(0, lambda: _on_done(entries))
            except Exception:
                pass
        threading.Thread(target=_bg, daemon=True).start()

    def _undo_batch(self):
        focused = self.tree_history.focus()
        if not focused:
            messagebox.showinfo("Select Batch", "Please select a batch from the history table to undo.")
            return

        vals = self.tree_history.item(focused, "values")
        if not vals:
            return

        batch_id = vals[0]
        status = vals[5]
        if status == "ROLLED_BACK":
            messagebox.showinfo("Already Undone", f"Batch '{batch_id}' has already been rolled back.")
            return

        confirm = messagebox.askyesno(
            "Confirm Undo Operation",
            f"Undo all movements in batch '{batch_id}'?\n\nFiles will be restored to their original locations."
        )
        if not confirm:
            return

        def _undo_task(cancel_event, queue):
            return self.undo_mgr.undo_batch(batch_id)

        def _on_undo_done(res):
            if res.success:
                messagebox.showinfo("Undo Successful", f"Successfully restored {res.restored_count} file(s).")
            else:
                messagebox.showwarning(
                    "Undo Completed with Errors",
                    f"Restored {res.restored_count} file(s), failed {res.failed_count}.\n\n" + "\n".join(res.errors[:5])
                )
            self.refresh_history()

        self.worker.start(target=_undo_task, on_complete=_on_undo_done, thread_name="OrganixUndoWorker")

    def _restore_quarantined(self):
        focused = self.tree_quar.focus()
        if not focused:
            messagebox.showinfo("Select File", "Please select a quarantined file to restore.")
            return

        vals = self.tree_quar.item(focused, "values")
        qid = vals[0]
        fname = vals[1]

        if not messagebox.askyesno("Restore File", f"Restore '{fname}' back to its original location?"):
            return

        try:
            dest = self.quarantine_mgr.restore_file(qid)
            messagebox.showinfo("Restore Complete", f"Restored successfully to:\n{dest}")
            self.refresh_quarantine()
        except Exception as exc:
            messagebox.showerror("Restore Failed", str(exc))

    def _trash_quarantined(self):
        focused = self.tree_quar.focus()
        if not focused:
            messagebox.showinfo("Select File", "Please select a file to trash.")
            return

        vals = self.tree_quar.item(focused, "values")
        qid = vals[0]
        fname = vals[1]

        if not messagebox.askyesno("Delete to Recycle Bin", f"Send '{fname}' from quarantine to the Windows Recycle Bin?"):
            return

        try:
            self.quarantine_mgr.delete_quarantined(qid, use_recycle_bin=True)
            messagebox.showinfo("File Trashed", f"Sent '{fname}' to the Recycle Bin.")
            self.refresh_quarantine()
        except Exception as exc:
            messagebox.showerror("Error", str(exc))
