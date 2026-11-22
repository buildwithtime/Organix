"""
Modern Settings and Application Preferences View Panel.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Optional

from organix.core.settings import AppSettings


class SettingsView(ttk.Frame):
    """
    Settings & Application Preferences Workspace.
    """

    def __init__(self, parent: ttk.Widget, on_save_callback=None):
        super().__init__(parent)
        self.on_save_callback = on_save_callback
        self.settings = AppSettings.load()

        self.theme_var = tk.StringVar(value=self.settings.theme)
        self.depth_var = tk.StringVar(value=self.settings.default_scan_depth)
        self.threshold_var = tk.StringVar(value=str(self.settings.default_creator_threshold))
        self.cleanup_days_var = tk.StringVar(value=str(self.settings.cleanup_age_threshold_days))
        self.history_days_var = tk.StringVar(value=str(self.settings.history_retention_days))

        self.confirm_move_var = tk.BooleanVar(value=self.settings.confirm_before_move)
        self.confirm_recycle_var = tk.BooleanVar(value=self.settings.confirm_before_recycle)
        self.auto_resolve_var = tk.BooleanVar(value=self.settings.auto_resolve_collision)

        self.status_var = tk.StringVar(value="Preferences loaded.")

        self._build_ui()

    def _build_ui(self):
        container = ttk.Frame(self, padding=16)
        container.pack(fill="both", expand=True)

        # 1. Header
        header = ttk.Frame(container)
        header.pack(fill="x", pady=(0, 12))
        ttk.Label(header, text="Settings & Preferences", style="PageTitle.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Global application configuration, safety guardrails, and persistent preferences",
            style="PageSubtitle.TLabel"
        ).pack(anchor="w", pady=(2, 0))

        # 2. General Defaults Card
        f1 = ttk.LabelFrame(container, text="General & Scanner Defaults", style="Card.TLabelframe", padding=12)
        f1.pack(fill="x", pady=(0, 10))

        r1 = ttk.Frame(f1, style="Surface.TFrame")
        r1.pack(fill="x", pady=(0, 6))
        ttk.Label(r1, text="Default Scan Depth:", width=22).pack(side="left")
        ttk.Combobox(
            r1, textvariable=self.depth_var,
            values=["Unlimited", "1", "2", "3", "5"],
            state="readonly", width=12
        ).pack(side="left")

        r2 = ttk.Frame(f1, style="Surface.TFrame")
        r2.pack(fill="x")
        ttk.Label(r2, text="Default Creator Threshold:", width=22).pack(side="left")
        ttk.Entry(r2, textvariable=self.threshold_var, width=6).pack(side="left", padx=(0, 10))
        ttk.Label(r2, text="minimum files per creator group in Smart Organizer", style="Muted.TLabel").pack(side="left")

        # 3. Safety Principles Card
        f2 = ttk.LabelFrame(container, text="Safety Guardrails & Cleanup Policies", style="Card.TLabelframe", padding=12)
        f2.pack(fill="x", pady=(0, 10))

        ttk.Checkbutton(f2, text="Always require preview and explicit confirmation before moving files", variable=self.confirm_move_var).pack(anchor="w", pady=3)
        ttk.Checkbutton(f2, text="Always confirm before sending files to Windows Recycle Bin", variable=self.confirm_recycle_var).pack(anchor="w", pady=3)
        ttk.Checkbutton(f2, text="Auto-resolve filename collisions with numbered suffix (e.g. file_1.ext)", variable=self.auto_resolve_var).pack(anchor="w", pady=3)

        r_days = ttk.Frame(f2, style="Surface.TFrame")
        r_days.pack(fill="x", pady=(6, 0))
        ttk.Label(r_days, text="Default Stale File Age:").pack(side="left", padx=(0, 4))
        ttk.Entry(r_days, textvariable=self.cleanup_days_var, width=5).pack(side="left", padx=(0, 4))
        ttk.Label(r_days, text="days in Cleanup Assistant", style="Muted.TLabel").pack(side="left")

        # 4. Storage & Retention Card
        f3 = ttk.LabelFrame(container, text="Database Storage & Audit Ledger", style="Card.TLabelframe", padding=12)
        f3.pack(fill="x", pady=(0, 12))

        r3 = ttk.Frame(f3, style="Surface.TFrame")
        r3.pack(fill="x")
        ttk.Label(r3, text="History Retention:").pack(side="left", padx=(0, 4))
        ttk.Entry(r3, textvariable=self.history_days_var, width=5).pack(side="left", padx=(0, 4))
        ttk.Label(r3, text="days of operation transactions stored in SQLite WAL", style="Muted.TLabel").pack(side="left")

        # 5. Save Action Bar
        act_bar = ttk.Frame(container)
        act_bar.pack(fill="x", pady=8)

        ttk.Button(act_bar, text="💾 Save Preferences", style="Primary.TButton", command=self._save).pack(side="left", padx=(0, 10))
        ttk.Button(act_bar, text="↺ Reset Defaults", command=self._reset_defaults).pack(side="left", padx=(0, 16))
        ttk.Label(act_bar, textvariable=self.status_var, style="PageSubtitle.TLabel").pack(side="left")

    def _save(self):
        try:
            th = int(self.threshold_var.get().strip())
            c_days = int(self.cleanup_days_var.get().strip())
            h_days = int(self.history_days_var.get().strip())
        except ValueError:
            messagebox.showerror("Invalid Input", "Please enter valid whole numbers for numeric fields.")
            return

        self.settings.theme = self.theme_var.get()
        self.settings.default_scan_depth = self.depth_var.get()
        self.settings.default_creator_threshold = th
        self.settings.cleanup_age_threshold_days = c_days
        self.settings.history_retention_days = h_days

        self.settings.confirm_before_move = self.confirm_move_var.get()
        self.settings.confirm_before_recycle = self.confirm_recycle_var.get()
        self.settings.auto_resolve_collision = self.auto_resolve_var.get()

        self.settings.save()
        self.status_var.set("Preferences saved successfully.")
        messagebox.showinfo("Settings Saved", "Your preferences have been saved.")

        if self.on_save_callback:
            self.on_save_callback(self.settings)

    def _reset_defaults(self):
        if not messagebox.askyesno("Reset Preferences", "Reset all preferences back to factory defaults?"):
            return

        self.settings = AppSettings()
        self.settings.save()

        self.theme_var.set(self.settings.theme)
        self.depth_var.set(self.settings.default_scan_depth)
        self.threshold_var.set(str(self.settings.default_creator_threshold))
        self.cleanup_days_var.set(str(self.settings.cleanup_age_threshold_days))
        self.history_days_var.set(str(self.settings.history_retention_days))

        self.confirm_move_var.set(self.settings.confirm_before_move)
        self.confirm_recycle_var.set(self.settings.confirm_before_recycle)
        self.auto_resolve_var.set(self.settings.auto_resolve_collision)

        self.status_var.set("Reset to default preferences.")
        if self.on_save_callback:
            self.on_save_callback(self.settings)
