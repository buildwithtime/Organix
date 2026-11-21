"""
Folder Monitoring & Automation View Panel.
"""

from __future__ import annotations

import os
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from organix.modules.monitor.profiles import AutomationProfile, AutomationRule
from organix.modules.monitor.service import FolderMonitorService, MonitorEvent


class MonitorView(ttk.Frame):
    """
    Folder Monitoring & Automation Workspace.
    """

    def __init__(self, parent: ttk.Widget, service: Optional[FolderMonitorService] = None):
        super().__init__(parent)
        self.service = service or FolderMonitorService()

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

        self._build_ui()
        self.service.add_event_callback(self._on_service_event)

    def _build_ui(self):
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill="both", expand=True)

        # 1. Header
        ttk.Label(
            outer,
            text="Folder Monitoring & Automation — Controlled Background Watcher",
            font=("Segoe UI", 14, "bold"),
            foreground="#1A237E"
        ).pack(anchor="w", pady=(0, 6))

        # 2. Watcher Configuration Card
        cfg_frame = ttk.LabelFrame(outer, text="Monitoring Configuration", padding=10)
        cfg_frame.pack(fill="x", pady=4)

        # Row 1: Folder
        r1 = ttk.Frame(cfg_frame)
        r1.pack(fill="x", pady=(0, 6))
        ttk.Label(r1, text="Watch Folder:", width=14).pack(side="left")
        ttk.Entry(r1, textvariable=self.folder_var).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(r1, text="Browse...", command=self._browse).pack(side="left")

        # Row 2: Options
        r2 = ttk.Frame(cfg_frame)
        r2.pack(fill="x")
        ttk.Label(r2, text="Check Every:").pack(side="left", padx=(0, 4))
        ttk.Entry(r2, textvariable=self.interval_var, width=4).pack(side="left", padx=(0, 4))
        ttk.Label(r2, text="seconds").pack(side="left", padx=(0, 20))

        ttk.Checkbutton(
            r2,
            text="Auto-Move Files (Automatic Execution Mode)",
            variable=self.auto_exec_var
        ).pack(side="left")

        # 3. Control Buttons Bar
        btn_bar = ttk.Frame(outer)
        btn_bar.pack(fill="x", pady=6)

        self.btn_start = ttk.Button(btn_bar, text="▶ Start Monitoring", command=self._start)
        self.btn_start.pack(side="left", padx=(0, 6))

        self.btn_pause = ttk.Button(btn_bar, text="⏸ Pause", command=self._pause_toggle, state="disabled")
        self.btn_pause.pack(side="left", padx=(0, 6))

        self.btn_stop = ttk.Button(btn_bar, text="⏹ Stop", command=self._stop, state="disabled")
        self.btn_stop.pack(side="left")

        self.lbl_indicator = ttk.Label(
            btn_bar, text="● STOPPED",
            font=("Segoe UI", 10, "bold"), foreground="#D32F2F"
        )
        self.lbl_indicator.pack(side="right", padx=10)

        # 4. Rules & Activity Notebook
        nb = ttk.Notebook(outer)
        nb.pack(fill="both", expand=True, pady=4)

        # Tab 1: Live Event Log
        tab_log = ttk.Frame(nb, padding=6)
        nb.add(tab_log, text=" 📜 Live Activity Log ")

        log_cols = ("time", "type", "file", "details")
        self.tree_log = ttk.Treeview(tab_log, columns=log_cols, show="headings", height=10)
        self.tree_log.heading("time", text="Timestamp")
        self.tree_log.heading("type", text="Event")
        self.tree_log.heading("file", text="File")
        self.tree_log.heading("details", text="Action Details")

        self.tree_log.column("time", width=150, anchor="w")
        self.tree_log.column("type", width=100, anchor="center")
        self.tree_log.column("file", width=240, anchor="w")
        self.tree_log.column("details", width=450, anchor="w")

        vsb1 = ttk.Scrollbar(tab_log, orient="vertical", command=self.tree_log.yview)
        self.tree_log.configure(yscrollcommand=vsb1.set)
        self.tree_log.pack(side="left", fill="both", expand=True)
        vsb1.pack(side="right", fill="y")

        # Tab 2: Rules Config
        tab_rules = ttk.Frame(nb, padding=6)
        nb.add(tab_rules, text=" ⚙️ Automation Rules (4) ")

        rule_cols = ("name", "pattern", "target", "status")
        self.tree_rules = ttk.Treeview(tab_rules, columns=rule_cols, show="headings", height=8)
        self.tree_rules.heading("name", text="Rule Name")
        self.tree_rules.heading("pattern", text="Matching Pattern")
        self.tree_rules.heading("target", text="Target Subfolder")
        self.tree_rules.heading("status", text="Enabled")

        self.tree_rules.column("name", width=220, anchor="w")
        self.tree_rules.column("pattern", width=300, anchor="w")
        self.tree_rules.column("target", width=180, anchor="w")
        self.tree_rules.column("status", width=90, anchor="center")

        self.tree_rules.pack(fill="both", expand=True)
        for r in self.rules:
            self.tree_rules.insert("", "end", values=(r.rule_name, r.pattern, r.destination_subfolder, "✔ Active" if r.enabled else "—"))

        # 5. Status Label
        ttk.Label(outer, textvariable=self.status_var, font=("Segoe UI", 9)).pack(anchor="w", pady=(4, 0))

    def _browse(self):
        selected = filedialog.askdirectory(initialdir=self.folder_var.get())
        if selected:
            self.folder_var.set(selected)

    def _start(self):
        target = self.folder_var.get().strip()
        if not target or not Path(target).is_dir():
            messagebox.showerror("Invalid Folder", "Please select a valid existing directory.")
            return

        try:
            sec = int(self.interval_var.get().strip())
        except ValueError:
            sec = 3

        profile = AutomationProfile(
            profile_id="prof-active",
            profile_name="Active Folder Profile",
            watch_folder=Path(target),
            rules=self.rules,
            poll_interval_seconds=sec,
            enabled=True,
            auto_execute=self.auto_exec_var.get(),
        )

        self.service.start(profile)

        self.btn_start.config(state="disabled")
        self.btn_pause.config(state="normal", text="⏸ Pause")
        self.btn_stop.config(state="normal")
        self.lbl_indicator.config(text="● RUNNING", foreground="#2E7D32")
        self.status_var.set(f"Monitoring '{target}' every {sec}s (Auto-Execute: {'ON' if profile.auto_execute else 'OFF (Preview Log Only)'}).")

    def _pause_toggle(self):
        if self.service.is_paused():
            self.service.resume()
            self.btn_pause.config(text="⏸ Pause")
            self.lbl_indicator.config(text="● RUNNING", foreground="#2E7D32")
            self.status_var.set("Monitoring resumed.")
        else:
            self.service.pause()
            self.btn_pause.config(text="▶ Resume")
            self.lbl_indicator.config(text="● PAUSED", foreground="#F57C00")
            self.status_var.set("Monitoring paused.")

    def _stop(self):
        self.service.stop()
        self.btn_start.config(state="normal")
        self.btn_pause.config(state="disabled", text="⏸ Pause")
        self.btn_stop.config(state="disabled")
        self.lbl_indicator.config(text="● STOPPED", foreground="#D32F2F")
        self.status_var.set("Monitoring stopped.")

    def _on_service_event(self, evt: MonitorEvent):
        # Insert at top of tree
        self.tree_log.insert(
            "", 0,
            values=(evt.timestamp, evt.event_type, evt.filename, evt.details)
        )
