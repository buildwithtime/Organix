"""
Smart File Organizer View Panel.
Refactored from original/file_organizer_v2_2.py with decoupled service orchestration.
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from organix.modules.organizer.rules import OrganizationPlan
from organix.modules.organizer.service import OrganizerService


class OrganizerView(ttk.Frame):
    """
    Smart File Organizer View Panel.
    
    Provides:
    - Target directory browsing
    - Threshold configuration and extension filtering
    - Two-step workflow: 1. Analyze / Preview -> 2. Confirm & Move
    - Live Treeview table with dual scrollbars
    - Non-overwriting safe destination resolution
    """

    def __init__(self, parent: ttk.Widget, service: Optional[OrganizerService] = None):
        super().__init__(parent)
        self.service = service or OrganizerService()

        self.folder_var = tk.StringVar()
        self.threshold_var = tk.StringVar(value="5")
        self.extensions_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Select the folder containing your media files.")

        self.current_plan: Optional[OrganizationPlan] = None

        self._build_ui()

    def _build_ui(self):
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill="both", expand=True)

        # 1. Title Banner
        ttk.Label(
            outer,
            text="Smart File Organizer — Group by Creator Name",
            font=("Segoe UI", 14, "bold"),
            foreground="#1A237E"
        ).pack(anchor="w", pady=(0, 8))

        # 2. Directory Selection Row
        folder_row = ttk.Frame(outer)
        folder_row.pack(fill="x", pady=4)
        ttk.Label(folder_row, text="Folder:", width=8).pack(side="left")
        ttk.Entry(folder_row, textvariable=self.folder_var).pack(
            side="left", fill="x", expand=True, padx=(0, 8)
        )
        ttk.Button(folder_row, text="Browse...", command=self._browse).pack(side="left")

        # 3. Settings Card
        settings = ttk.LabelFrame(outer, text="Grouping & Filter Settings", padding=10)
        settings.pack(fill="x", pady=8)

        ttk.Label(settings, text="Minimum files per creator:").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Spinbox(settings, from_=1, to=999, textvariable=self.threshold_var, width=6).grid(
            row=0, column=1, sticky="w", padx=(8, 24)
        )

        ttk.Label(settings, text="Extensions (optional):").grid(
            row=0, column=2, sticky="w"
        )
        ttk.Entry(settings, textvariable=self.extensions_var, width=28).grid(
            row=0, column=3, sticky="w", padx=8
        )
        ttk.Label(
            settings,
            text="Example: jpg, png, mp4  |  blank = all file types",
            font=("Segoe UI", 8),
            foreground="#666666"
        ).grid(row=1, column=2, columnspan=2, sticky="w", padx=8, pady=(4, 0))

        # 4. Action Buttons
        actions = ttk.Frame(outer)
        actions.pack(fill="x", pady=6)
        ttk.Button(actions, text="1. Analyze / Preview", command=self._analyze).pack(
            side="left", padx=(0, 8)
        )
        self.move_button = ttk.Button(
            actions, text="2. Move Files into Creator Folders",
            command=self._move_files, state="disabled"
        )
        self.move_button.pack(side="left")

        # 5. Preview Table with Dual Scrollbars
        preview_frame = ttk.Frame(outer)
        preview_frame.pack(fill="both", expand=True, pady=6)

        columns = ("creator", "count", "filename", "destination")
        self.table = ttk.Treeview(
            preview_frame, columns=columns, show="headings", height=14
        )
        headings = {
            "creator": "Creator Name",
            "count": "Group Size",
            "filename": "Source Filename",
            "destination": "Destination Folder",
        }
        widths = {"creator": 180, "count": 90, "filename": 380, "destination": 420}
        for col in columns:
            self.table.heading(col, text=headings[col])
            self.table.column(col, width=widths[col], minwidth=80, stretch=(col != "count"), anchor="w")

        vsb = ttk.Scrollbar(preview_frame, orient="vertical", command=self.table.yview)
        hsb = ttk.Scrollbar(preview_frame, orient="horizontal", command=self.table.xview)
        self.table.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.table.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        preview_frame.rowconfigure(0, weight=1)
        preview_frame.columnconfigure(0, weight=1)

        # 6. Status Label
        ttk.Label(outer, textvariable=self.status_var, font=("Segoe UI", 9)).pack(anchor="w", pady=(4, 0))

    def _browse(self):
        selected = filedialog.askdirectory(title="Select folder containing files", initialdir=self.folder_var.get())
        if selected:
            self.folder_var.set(selected)
            self.current_plan = None
            self.move_button.config(state="disabled")
            self._clear_table()
            self.status_var.set(f"Selected folder: {selected}. Click 'Analyze / Preview' to scan.")

    def _clear_table(self):
        for item in self.table.get_children():
            self.table.delete(item)

    def _analyze(self):
        folder_text = self.folder_var.get().strip()
        if not folder_text or not Path(folder_text).is_dir():
            messagebox.showerror("Folder Required", "Please select a valid existing directory.")
            return

        try:
            threshold = int(self.threshold_var.get().strip())
            if threshold < 1:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid Threshold", "Enter a positive whole number for threshold (e.g. 5).")
            return

        raw_exts = self.extensions_var.get().strip()

        try:
            plan = self.service.create_plan(
                folder=folder_text,
                threshold=threshold,
                extensions_filter=raw_exts,
            )
        except Exception as exc:
            messagebox.showerror("Scan Failed", str(exc))
            return

        self.current_plan = plan
        self._clear_table()

        for item in plan.items:
            self.table.insert(
                "", "end",
                values=(item.creator_display, item.group_size, item.source_name, item.destination_folder)
            )

        self.status_var.set(
            f"Scanned {plan.total_files_scanned} files | Found {plan.total_groups_found} creator groups | "
            f"{plan.qualifying_groups_count} meet threshold ({threshold}+) | {plan.planned_count} files ready to move."
        )

        self.move_button.config(state="normal" if not plan.is_empty else "disabled")

        if plan.is_empty:
            messagebox.showinfo(
                "Analysis Complete",
                f"No creator has {threshold} or more matching files.\nNo files were changed."
            )

    def _move_files(self):
        if not self.current_plan or self.current_plan.is_empty:
            return

        plan = self.current_plan
        confirmation = messagebox.askyesno(
            "Confirm File Move",
            f"Move {plan.planned_count} file(s) into creator-named folders inside:\n\n"
            f"{plan.target_folder}\n\n"
            "Existing files will not be overwritten (unique numbering applied if needed).\n\n"
            "Proceed with file movement?"
        )
        if not confirmation:
            return

        summary = self.service.execute_plan(plan)

        self.current_plan = None
        self.move_button.config(state="disabled")
        self._clear_table()

        result_text = f"Moved {summary.moved_count} file(s)."
        if summary.failed_count > 0:
            result_text += f" {summary.failed_count} file(s) could not be moved."
            messagebox.showwarning(
                "Move Finished with Issues",
                result_text + "\n\n" + "\n".join(summary.failed_items[:15])
            )
        else:
            messagebox.showinfo("Move Complete", result_text)

        self.status_var.set(result_text + " Run Analyze again to check remaining files.")
