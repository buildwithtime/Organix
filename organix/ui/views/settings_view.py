"""
Settings and Application Preferences View Panel.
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
        outer = ttk.Frame(self, padding=14)
        outer.pack(fill="both", expand=True)

        # 1. Header
        ttk.Label(
            outer,
            text="Settings & Preferences — Global Configuration",
            font=("Segoe UI", 14, "bold"),
            foreground="#1A237E"
        ).pack(anchor="w", pady=(0, 8))

        # 2. General & Scanning Card
        f1 = ttk.LabelFrame(outer, text="General & Scanner Defaults", padding=10)
        f1.pack(fill="x", pady=4)

        r1 = ttk.Frame(f1)
        r1.pack(fill="x", pady=2)
        ttk.Label(r1, text="GUI Theme:", width=18).pack(side="left")
        ttk.Combobox(
            r1, textvariable=self.theme_var,
            values=["vista", "clam", "winnative", "default"],
            state="readonly", width=14
        ).pack(side="left", padx=(0, 20))

        ttk.Label(r1, text="Default Scan Depth:").pack(side="left", padx=(0, 4))
        ttk.Combobox(
            r1, textvariable=self.depth_var,
            values=["Unlimited", "1", "2", "3", "5"],
            state="readonly", width=10
        ).pack(side="left")

        r2 = ttk.Frame(f1)
        r2.pack(fill="x", pady=4)
        ttk.Label(r2, text="Default Threshold:", width=18).pack(side="left")
        ttk.Entry(r2, textvariable=self.threshold_var, width=6).pack(side="left", padx=(0, 20))
        ttk.Label(r2, text="files per creator group in Organizer", font=("Segoe UI", 8), foreground="#666666").pack(side="left")

        # 3. Safety & Cleanup Defaults Card
        f2 = ttk.LabelFrame(outer, text="Safety Principles & Cleanup Policies", padding=10)
        f2.pack(fill="x", pady=6)

        ttk.Checkbutton(f2, text="Always require preview and confirmation before moving files", variable=self.confirm_move_var).pack(anchor="w", pady=2)
        ttk.Checkbutton(f2, text="Always require confirmation before sending files to Recycle Bin", variable=self.confirm_recycle_var).pack(anchor="w", pady=2)
        ttk.Checkbutton(f2, text="Auto-resolve filename collisions with (1), (2) numbering (Never Overwrite)", variable=self.auto_resolve_var).pack(anchor="w", pady=2)

        r_clean = ttk.Frame(f2)
        r_clean.pack(fill="x", pady=4)
        ttk.Label(r_clean, text="Old file age threshold:").pack(side="left", padx=(0, 4))
        ttk.Entry(r_clean, textvariable=self.cleanup_days_var, width=6).pack(side="left", padx=(0, 4))
        ttk.Label(r_clean, text="days").pack(side="left")

        # 4. Exclusions Card
        f3 = ttk.LabelFrame(outer, text="Ignored / Excluded Folders (Comma Separated)", padding=10)
        f3.pack(fill="x", pady=6)
        self.entry_exclusions = ttk.Entry(f3)
        self.entry_exclusions.insert(0, ", ".join(self.settings.exclusions))
        self.entry_exclusions.pack(fill="x", pady=2)
        ttk.Label(
            f3,
            text="These folders are skipped by the Storage Scanner, Organizer, and Search to prevent circular loops.",
            font=("Segoe UI", 8),
            foreground="#666666"
        ).pack(anchor="w")

        # 5. Buttons Bar
        btn_bar = ttk.Frame(outer)
        btn_bar.pack(fill="x", pady=10)

        ttk.Button(btn_bar, text="💾 Save Preferences", command=self._save).pack(side="left", padx=(0, 8))
        ttk.Button(btn_bar, text="🔄 Reset to Defaults", command=self._reset).pack(side="left")

        ttk.Label(outer, textvariable=self.status_var, font=("Segoe UI", 9)).pack(anchor="w")

    def _save(self):
        try:
            th = int(self.threshold_var.get().strip())
        except ValueError:
            th = 5

        try:
            cdays = int(self.cleanup_days_var.get().strip())
        except ValueError:
            cdays = 90

        raw_excl = [p.strip() for p in self.entry_exclusions.get().split(",") if p.strip()]

        self.settings.theme = self.theme_var.get()
        self.settings.default_scan_depth = self.depth_var.get()
        self.settings.default_creator_threshold = th
        self.settings.cleanup_age_threshold_days = cdays
        self.settings.confirm_before_move = self.confirm_move_var.get()
        self.settings.confirm_before_recycle = self.confirm_recycle_var.get()
        self.settings.auto_resolve_collision = self.auto_resolve_var.get()
        self.settings.exclusions = raw_excl

        saved_path = self.settings.save()
        self.status_var.set(f"Settings saved to: {saved_path.name}")
        messagebox.showinfo("Settings Saved", "Your application preferences have been saved successfully.")

        if self.on_save_callback:
            self.on_save_callback(self.settings)

    def _reset(self):
        confirm = messagebox.askyesno("Reset Preferences", "Reset all settings to default values?")
        if not confirm:
            return

        self.settings = AppSettings()
        self.theme_var.set(self.settings.theme)
        self.depth_var.set(self.settings.default_scan_depth)
        self.threshold_var.set(str(self.settings.default_creator_threshold))
        self.cleanup_days_var.set(str(self.settings.cleanup_age_threshold_days))
        self.confirm_move_var.set(self.settings.confirm_before_move)
        self.confirm_recycle_var.set(self.settings.confirm_before_recycle)
        self.auto_resolve_var.set(self.settings.auto_resolve_collision)
        self.entry_exclusions.delete(0, "end")
        self.entry_exclusions.insert(0, ", ".join(self.settings.exclusions))

        self.status_var.set("Reset to default settings.")
