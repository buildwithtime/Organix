"""
Modern Folder Monitoring & Automation View Panel.
Thread-safe background directory watcher with queue-dispatched UI event updates.
"""

from __future__ import annotations

import os
import queue
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from organix.modules.monitor.profiles import AutomationProfile, AutomationRule
from organix.modules.monitor.service import FolderMonitorService, MonitorEvent


class MonitorView(ttk.Frame):
    """
    Folder Monitoring & Automation Workspace.
    Watches designated directories safely and dispatches UI updates onto the Tkinter main thread.
    """

    def __init__(self, parent: ttk.Widget, service: Optional[FolderMonitorService] = None):
        super().__init__(parent)
        self.service = service or FolderMonitorService()
        self.event_queue: queue.Queue[MonitorEvent] = queue.Queue()

        self.folder_var = tk.StringVar(value=os.getcwd())
        self.interval_var = tk.StringVar(value="3")
        self.auto_exec_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="Monitoring stopped.")

        self.rules: list[AutomationRule] = [
            AutomationRule("r1", "Images to Subfolder", "*.jpg, *.jpeg, *.png, *.gif, *.webp", "Images", True),
            AutomationRule("r2", "Videos to Subfolder", "*.mp4, *.mkv, *.mov, *.webm", "Videos", True),
            AutomationRule("r3", "Documents to Subfolder", "*.pdf, *.docx, *.xlsx, *.txt", "Documents", True),
            AutomationRule("r4", "Archives to Subfolder", "*.zip, *.rar, *.7z, *.tar.gz", "Archives", True),
        ]

        self._poll_id: Optional[str] = None
        self._build_ui()
        self.service.add_event_callback(self._on_service_event)
        self._poll_event_queue()

    def destroy(self):
        if self._poll_id is not None:
            try:
                self.after_cancel(self._poll_id)
            except Exception:
                pass
            self._poll_id = None
        super().destroy()

    def _build_ui(self):
        container = ttk.Frame(self, padding=16)
        container.pack(fill="both", expand=True)

        # 1. Header
        header = ttk.Frame(container)
        header.pack(fill="x", pady=(0, 12))
        ttk.Label(header, text="Folder Monitoring & Automation", style="PageTitle.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Non-blocking background directory watcher with rule-based auto-movement and activity logging",
            style="PageSubtitle.TLabel"
        ).pack(anchor="w", pady=(2, 0))

        # 2. Watcher Configuration Card
        cfg_card = ttk.LabelFrame(container, text="Monitoring Parameters", style="Card.TLabelframe", padding=12)
        cfg_card.pack(fill="x", pady=(0, 10))

        # Row 1: Folder
        r1 = ttk.Frame(cfg_card, style="Surface.TFrame")
        r1.pack(fill="x", pady=(0, 8))
        ttk.Label(r1, text="Watch Folder:", style="CardTitle.TLabel", width=14).pack(side="left")
        ttk.Entry(r1, textvariable=self.folder_var, font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(r1, text="Browse...", command=self._browse).pack(side="left")

        # Row 2: Options & Trigger Buttons
        r2 = ttk.Frame(cfg_card, style="Surface.TFrame")
        r2.pack(fill="x")
        ttk.Label(r2, text="Poll Interval:").pack(side="left", padx=(0, 4))
        ttk.Entry(r2, textvariable=self.interval_var, width=4).pack(side="left", padx=(0, 4))
        ttk.Label(r2, text="sec").pack(side="left", padx=(0, 20))

        ttk.Checkbutton(
            r2,
            text="Auto-Move Files into Target Subfolders",
            variable=self.auto_exec_var
        ).pack(side="left", padx=(0, 24))

        self.btn_start = ttk.Button(r2, text="▶ Start Watcher", style="Primary.TButton", command=self._start)
        self.btn_start.pack(side="left", padx=(0, 6))

        self.btn_pause = ttk.Button(r2, text="⏸ Pause", command=self._pause_toggle, state="disabled")
        self.btn_pause.pack(side="left", padx=(0, 6))

        self.btn_stop = ttk.Button(r2, text="⏹ Stop", command=self._stop, state="disabled")
        self.btn_stop.pack(side="left", padx=(0, 16))

        self.lbl_indicator = ttk.Label(
            r2, text="● STOPPED",
            font=("Segoe UI", 9, "bold"), foreground="#DC2626"
        )
        self.lbl_indicator.pack(side="right", padx=10)

        # 3. Status Bar
        self.lbl_status = ttk.Label(container, textvariable=self.status_var, style="PageSubtitle.TLabel")
        self.lbl_status.pack(anchor="w", pady=(0, 8))

        # 4. Notebook for Rules & Activity Log
        nb = ttk.Notebook(container)
        nb.pack(fill="both", expand=True)

        # Tab 1: Live Event Log
        self.tab_log = ttk.Frame(nb, padding=10)
        nb.add(self.tab_log, text=" 📜 Live Watcher Activity Log ")

        cols = ("time", "type", "file", "details")
        self.tree_log = ttk.Treeview(self.tab_log, columns=cols, show="headings", height=12)
        self.tree_log.heading("time", text="Timestamp")
        self.tree_log.heading("type", text="Event")
        self.tree_log.heading("file", text="Target Item")
        self.tree_log.heading("details", text="Activity Details")

        self.tree_log.column("time", width=140, anchor="w")
        self.tree_log.column("type", width=100, anchor="center")
        self.tree_log.column("file", width=220, anchor="w")
        self.tree_log.column("details", width=480, anchor="w")

        vsb = ttk.Scrollbar(self.tab_log, orient="vertical", command=self.tree_log.yview)
        self.tree_log.configure(yscrollcommand=vsb.set)
        self.tree_log.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        # Tab 2: Configured Rules
        self.tab_rules = ttk.Frame(nb, padding=10)
        nb.add(self.tab_rules, text=" ⚙️ Automation Rules (4 Active) ")

        rcols = ("name", "pattern", "dest")
        self.tree_rules = ttk.Treeview(self.tab_rules, columns=rcols, show="headings", height=8)
        self.tree_rules.heading("name", text="Rule Description")
        self.tree_rules.heading("pattern", text="Match Patterns")
        self.tree_rules.heading("dest", text="Target Destination Subfolder")

        self.tree_rules.column("name", width=240, anchor="w")
        self.tree_rules.column("pattern", width=380, anchor="w")
        self.tree_rules.column("dest", width=240, anchor="w")

        self.tree_rules.pack(fill="both", expand=True)
        for r in self.rules:
            self.tree_rules.insert("", "end", values=(r.rule_name, r.pattern, r.destination_subfolder))

    def _browse(self):
        selected = filedialog.askdirectory(initialdir=self.folder_var.get())
        if selected:
            self.folder_var.set(selected)

    def _start(self):
        target = self.folder_var.get().strip()
        if not target or not Path(target).is_dir():
            messagebox.showerror("Invalid Directory", "Please select a valid directory to monitor.")
            return

        try:
            sec = int(self.interval_var.get().strip())
            if sec < 1:
                sec = 1
        except ValueError:
            sec = 3

        profile = AutomationProfile(
            profile_name="Live Profile",
            watch_folder=Path(target),
            rules=self.rules,
            poll_interval_seconds=sec,
            auto_execute=self.auto_exec_var.get(),
        )

        self.service.start(profile)

        self.btn_start.config(state="disabled")
        self.btn_pause.config(state="normal", text="⏸ Pause")
        self.btn_stop.config(state="normal")
        self.lbl_indicator.config(text="● RUNNING", foreground="#10B981")
        self.status_var.set(f"Monitoring '{target}' every {sec}s (Auto-Execute: {'ON' if profile.auto_execute else 'OFF (Preview Log Only)'}).")

    def _pause_toggle(self):
        if self.service.is_paused():
            self.service.resume()
            self.btn_pause.config(text="⏸ Pause")
            self.lbl_indicator.config(text="● RUNNING", foreground="#10B981")
            self.status_var.set("Monitoring resumed.")
        else:
            self.service.pause()
            self.btn_pause.config(text="▶ Resume")
            self.lbl_indicator.config(text="● PAUSED", foreground="#F59E0B")
            self.status_var.set("Monitoring paused.")

    def _stop(self):
        self.service.stop()
        self.btn_start.config(state="normal")
        self.btn_pause.config(state="disabled", text="⏸ Pause")
        self.btn_stop.config(state="disabled")
        self.lbl_indicator.config(text="● STOPPED", foreground="#DC2626")
        self.status_var.set("Monitoring stopped.")

    def _on_service_event(self, evt: MonitorEvent):
        """Thread-safe event callback: push to queue for main thread consumption."""
        self.event_queue.put(evt)

    def _poll_event_queue(self):
        """Consume queued events strictly on Tkinter's main thread."""
        if not self.winfo_exists():
            return

        try:
            count = 0
            while count < 20:
                evt = self.event_queue.get_nowait()
                self.tree_log.insert(
                    "", 0,
                    values=(evt.timestamp, evt.event_type, evt.filename, evt.details)
                )
                count += 1
                # Cap log size to 500 rows to prevent memory bloat
                children = self.tree_log.get_children()
                if len(children) > 500:
                    for old_item in children[500:]:
                        self.tree_log.delete(old_item)
        except queue.Empty:
            pass

        if self.winfo_exists():
            self._poll_id = self.after(200, self._poll_event_queue)
