"""
Organix Main Application Window Shell.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from organix import __version__
from organix.ui.views.dashboard_view import DashboardView


class OrganixApp:
    """
    Main application shell hosting modular workspaces:
    - Tab 1: Storage Scanner & File Intelligence Dashboard (Active - Milestone 1)
    - Tab 2: Smart File Organizer (Milestone 2)
    """

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(f"Organix v{__version__} — File Management Platform")
        self.root.geometry("1100x750")
        self.root.minsize(900, 600)

        self._configure_styles()
        self._build_shell()

    def _configure_styles(self):
        style = ttk.Style()
        # Use native platform theme (vista/winnative on Windows)
        available_themes = style.theme_names()
        for preferred in ("vista", "clam", "winnative", "default"):
            if preferred in available_themes:
                style.theme_use(preferred)
                break

        # Base typography
        style.configure(".", font=("Segoe UI", 9))
        style.configure("Header.TLabel", font=("Segoe UI", 16, "bold"), foreground="#1A237E")
        style.configure("Subheader.TLabel", font=("Segoe UI", 9), foreground="#546E7A")
        style.configure("Nav.TNotebook.Tab", font=("Segoe UI", 10, "bold"), padding=[12, 6])

    def _build_shell(self):
        # 1. Application Brand Header
        header_frame = ttk.Frame(self.root, padding=(14, 10, 14, 6))
        header_frame.pack(fill="x")

        title_row = ttk.Frame(header_frame)
        title_row.pack(fill="x")

        ttk.Label(title_row, text="ORGANIX", style="Header.TLabel").pack(side="left")
        ttk.Label(
            title_row,
            text=f" v{__version__}  |  Offline-First Windows File Management",
            style="Subheader.TLabel"
        ).pack(side="left", padx=(8, 0), pady=(4, 0))

        # 2. Main Module Navigation Tabs
        self.nav_notebook = ttk.Notebook(self.root, style="Nav.TNotebook")
        self.nav_notebook.pack(fill="both", expand=True, padx=8, pady=(4, 4))

        # Module 1: Storage Scanner & Intelligence Dashboard
        self.dashboard_tab = DashboardView(self.nav_notebook)
        self.nav_notebook.add(self.dashboard_tab, text=" 📊 Storage Scanner & Dashboard ")

        # Module 2: Smart File Organizer (Prepared for Milestone 2)
        self.organizer_tab = ttk.Frame(self.nav_notebook, padding=20)
        self.nav_notebook.add(self.organizer_tab, text=" 📁 Smart File Organizer ")
        self._build_organizer_placeholder(self.organizer_tab)

        # 3. Status Bar
        status_bar = ttk.Frame(self.root, relief="sunken", padding=(8, 2))
        status_bar.pack(fill="x", side="bottom")
        ttk.Label(
            status_bar,
            text="Organix Core Ready  |  Offline Mode  |  Safety Invariants: Active",
            font=("Segoe UI", 8),
            foreground="#555555"
        ).pack(side="left")

    def _build_organizer_placeholder(self, parent: ttk.Frame):
        ttk.Label(
            parent,
            text="Smart File Organizer",
            font=("Segoe UI", 14, "bold")
        ).pack(anchor="w", pady=(10, 5))
        ttk.Label(
            parent,
            text="Milestone 2 Target: Group media by creator name, formatted handles, date markers, and safe destinations.\n(Refactored from original/file_organizer_v2_2.py)",
            font=("Segoe UI", 10),
            foreground="#666666"
        ).pack(anchor="w", pady=(0, 20))


def run_app():
    root = tk.Tk()
    app = OrganixApp(root)
    root.mainloop()


if __name__ == "__main__":
    run_app()
