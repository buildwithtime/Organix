"""
Organix Main Application Window Shell.
Houses all 9 integrated workspaces in a unified, accessible interface.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from organix import __version__
from organix.core.settings import AppSettings
from organix.ui.views.cleanup_view import CleanupView
from organix.ui.views.compare_view import CompareView
from organix.ui.views.dashboard_view import DashboardView
from organix.ui.views.history_view import HistoryView
from organix.ui.views.monitor_view import MonitorView
from organix.ui.views.organizer_view import OrganizerView
from organix.ui.views.renamer_view import RenamerView
from organix.ui.views.search_view import SearchView
from organix.ui.views.settings_view import SettingsView


class OrganixApp:
    """
    Main application shell hosting all 9 modular workspaces.
    """

    def __init__(self, root: tk.Tk):
        self.root = root
        self.settings = AppSettings.load()

        self.root.title(f"Organix v{__version__} — File Management Platform")
        self.root.geometry("1180x780")
        self.root.minsize(980, 640)

        self._configure_styles()
        self._build_shell()
        self._bind_shortcuts()

        # Graceful shutdown handler
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _configure_styles(self):
        style = ttk.Style()
        theme_to_use = self.settings.theme
        available_themes = style.theme_names()

        if theme_to_use in available_themes:
            style.theme_use(theme_to_use)
        else:
            for preferred in ("vista", "clam", "winnative", "default"):
                if preferred in available_themes:
                    style.theme_use(preferred)
                    break

        style.configure(".", font=("Segoe UI", 9))
        style.configure("Header.TLabel", font=("Segoe UI", 16, "bold"), foreground="#1A237E")
        style.configure("Subheader.TLabel", font=("Segoe UI", 9), foreground="#546E7A")
        style.configure("Nav.TNotebook.Tab", font=("Segoe UI", 9, "bold"), padding=[10, 5])
        style.configure("Status.TLabel", font=("Segoe UI", 8), foreground="#555555")

    def _build_shell(self):
        # 1. Header Frame
        header_frame = ttk.Frame(self.root, padding=(14, 10, 14, 4))
        header_frame.pack(fill="x")

        title_row = ttk.Frame(header_frame)
        title_row.pack(fill="x")

        ttk.Label(title_row, text="ORGANIX", style="Header.TLabel").pack(side="left")
        ttk.Label(
            title_row,
            text=f" v{__version__}  |  Offline-First Windows File Management Platform",
            style="Subheader.TLabel"
        ).pack(side="left", padx=(8, 0), pady=(4, 0))

        # 2. Main Navigation Notebook (9 Workspaces)
        self.nav_notebook = ttk.Notebook(self.root, style="Nav.TNotebook")
        self.nav_notebook.pack(fill="both", expand=True, padx=8, pady=(2, 4))

        # Workspace 1: Storage Scanner & Dashboard
        self.tab_dashboard = DashboardView(self.nav_notebook)
        self.nav_notebook.add(self.tab_dashboard, text=" 📊 Dashboard ")

        # Workspace 2: Smart File Organizer
        self.tab_organizer = OrganizerView(self.nav_notebook)
        self.nav_notebook.add(self.tab_organizer, text=" 📁 Organizer ")

        # Workspace 3: Bulk Rename Studio
        self.tab_renamer = RenamerView(self.nav_notebook)
        self.nav_notebook.add(self.tab_renamer, text=" ✏️ Bulk Renamer ")

        # Workspace 4: Intelligent Cleanup & Duplicates
        self.tab_cleanup = CleanupView(self.nav_notebook)
        self.nav_notebook.add(self.tab_cleanup, text=" 🧹 Cleanup & Duplicates ")

        # Workspace 5: File Search & Query
        self.tab_search = SearchView(self.nav_notebook)
        self.nav_notebook.add(self.tab_search, text=" 🔍 Search ")

        # Workspace 6: Folder Comparison
        self.tab_compare = CompareView(self.nav_notebook)
        self.nav_notebook.add(self.tab_compare, text=" ⚖️ Folder Compare ")

        # Workspace 7: Folder Monitoring & Automation
        self.tab_monitor = MonitorView(self.nav_notebook)
        self.nav_notebook.add(self.tab_monitor, text=" 🕒 Automation ")

        # Workspace 8: History, Undo & Quarantine
        self.tab_history = HistoryView(self.nav_notebook)
        self.nav_notebook.add(self.tab_history, text=" 📜 History & Undo ")

        # Workspace 9: Settings & Preferences
        self.tab_settings = SettingsView(self.nav_notebook, on_save_callback=self._on_settings_saved)
        self.nav_notebook.add(self.tab_settings, text=" ⚙️ Settings ")

        # 3. Status Bar
        self.status_frame = ttk.Frame(self.root, relief="sunken", padding=(8, 3))
        self.status_frame.pack(fill="x", side="bottom")

        ttk.Label(
            self.status_frame,
            text="Organix Core Ready  |  Offline Mode  |  Safety Invariants: Active (Recycle Bin, SQLite WAL & Atomic Rollbacks)",
            style="Status.TLabel"
        ).pack(side="left")

        ttk.Label(
            self.status_frame,
            text="Hotkeys: Ctrl+1..9 switch tabs | Ctrl+Q exit",
            style="Status.TLabel"
        ).pack(side="right")

    def _bind_shortcuts(self):
        # Bind Ctrl+1 to Ctrl+9 to switch tabs
        for idx in range(9):
            self.root.bind(f"<Control-Key-{idx+1}>", lambda e, i=idx: self._select_tab(i))
        self.root.bind("<Control-q>", lambda e: self._on_close())
        self.root.bind("<Control-Q>", lambda e: self._on_close())

    def _select_tab(self, index: int):
        tabs = self.nav_notebook.tabs()
        if 0 <= index < len(tabs):
            self.nav_notebook.select(tabs[index])

    def _on_settings_saved(self, new_settings: AppSettings):
        self.settings = new_settings
        self._configure_styles()

    def _on_close(self):
        # Gracefully shut down background folder monitor if running
        try:
            if hasattr(self.tab_monitor, "service") and self.tab_monitor.service.is_running():
                self.tab_monitor.service.stop()
        except Exception:
            pass
        self.root.destroy()


def run_app():
    root = tk.Tk()
    app = OrganixApp(root)
    root.mainloop()


if __name__ == "__main__":
    run_app()
