"""
Organix Main Application Shell.
Modern Windows desktop architecture featuring a fixed left navigation sidebar,
fluid right content workspace, global keyboard shortcuts, and responsive background threads.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Optional

from organix import __version__
from organix.core.settings import AppSettings
from organix.ui.theme import (
    COLOR_BG,
    COLOR_SIDEBAR,
    COLOR_SIDEBAR_ACTIVE,
    COLOR_SIDEBAR_HOVER,
    apply_theme,
)
from organix.ui.views.cleanup_view import CleanupView
from organix.ui.views.compare_view import CompareView
from organix.ui.views.dashboard_view import DashboardView
from organix.ui.views.doc_compare_view import DocCompareView
from organix.ui.views.history_view import HistoryView
from organix.ui.views.monitor_view import MonitorView
from organix.ui.views.organizer_view import OrganizerView
from organix.ui.views.renamer_view import RenamerView
from organix.ui.views.search_view import SearchView
from organix.ui.views.settings_view import SettingsView


class NavItem(tk.Frame):
    """
    Modern styled sidebar navigation item with hover and active states.
    """

    def __init__(
        self,
        parent: tk.Widget,
        icon: str,
        title: str,
        index: int,
        on_click_callback,
    ):
        super().__init__(parent, bg=COLOR_SIDEBAR, height=42, cursor="hand2")
        self.pack_propagate(False)
        self.index = index
        self.on_click_callback = on_click_callback
        self.is_active = False

        # Left indicator bar (visible when active)
        self.indicator = tk.Frame(self, bg=COLOR_SIDEBAR, width=4)
        self.indicator.pack(side="left", fill="y")

        # Label container
        self.label = tk.Label(
            self,
            text=f" {icon}  {title}",
            font=("Segoe UI", 9, "normal"),
            fg="#94A3B8",
            bg=COLOR_SIDEBAR,
            anchor="w",
            padx=12
        )
        self.label.pack(side="left", fill="both", expand=True)

        # Bind click and hover
        for w in (self, self.label, self.indicator):
            w.bind("<Button-1>", lambda e: self.on_click_callback(self.index))
            w.bind("<Enter>", self._on_enter)
            w.bind("<Leave>", self._on_leave)

    def set_active(self, active: bool):
        self.is_active = active
        if active:
            self.configure(bg=COLOR_SIDEBAR_HOVER)
            self.indicator.configure(bg=COLOR_SIDEBAR_ACTIVE)
            self.label.configure(bg=COLOR_SIDEBAR_HOVER, fg="#FFFFFF", font=("Segoe UI", 9, "bold"))
        else:
            self.configure(bg=COLOR_SIDEBAR)
            self.indicator.configure(bg=COLOR_SIDEBAR)
            self.label.configure(bg=COLOR_SIDEBAR, fg="#94A3B8", font=("Segoe UI", 9, "normal"))

    def _on_enter(self, event):
        if not self.is_active:
            self.configure(bg=COLOR_SIDEBAR_HOVER)
            self.label.configure(bg=COLOR_SIDEBAR_HOVER, fg="#E2E8F0")

    def _on_leave(self, event):
        if not self.is_active:
            self.configure(bg=COLOR_SIDEBAR)
            self.label.configure(bg=COLOR_SIDEBAR, fg="#94A3B8")


class OrganixApp:
    """
    Main application shell hosting all 9 modular workspaces.
    """

    def __init__(self, root: tk.Tk):
        self.root = root
        self.settings = AppSettings.load()

        self.root.title(f"Organix v{__version__} — Windows File Management Platform")
        self.root.geometry("1240x820")
        self.root.minsize(1020, 680)

        # Apply modern Windows theme
        apply_theme(self.root)

        # Navigation definitions
        self.nav_items_data = [
            ("📊", "Dashboard", "Storage diagnostics & intelligence"),
            ("📁", "Smart Organizer", "Group files by creator name"),
            ("✏️", "Bulk Renamer", "Pattern & sequence transformations"),
            ("🧹", "Cleanup & Duplicates", "3-stage hashing & junk removal"),
            ("🔍", "File Search", "Multi-attribute discovery engine"),
            ("⚖️", "Folder Compare", "Recursive diff & safe sync"),
            ("📑", "Document Compare", "Side-by-side diff & text intelligence"),
            ("🕒", "Automation", "Background directory watcher"),
            ("📜", "History & Undo", "Transaction ledger & rollback"),
            ("⚙️", "Settings", "Preferences & safety guardrails"),
        ]

        self.nav_buttons: list[NavItem] = []
        self.workspaces: list[ttk.Frame] = []
        self.current_workspace_index: int = 0

        self._build_layout()
        self._bind_shortcuts()

        # Graceful shutdown handler
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # Activate initial workspace
        self.switch_workspace(0)

    def _build_layout(self):
        # 1. Main Root Shell Container
        shell = tk.Frame(self.root, bg=COLOR_BG)
        shell.pack(fill="both", expand=True)

        # 2. Fixed Left Navigation Sidebar (~230px)
        self.sidebar = tk.Frame(shell, bg=COLOR_SIDEBAR, width=230)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        # Sidebar Header / Logo
        brand_frame = tk.Frame(self.sidebar, bg=COLOR_SIDEBAR, padx=16, pady=16)
        brand_frame.pack(fill="x")

        logo_row = tk.Frame(brand_frame, bg=COLOR_SIDEBAR)
        logo_row.pack(anchor="w")

        tk.Label(
            logo_row,
            text="⬡ ORGANIX",
            font=("Segoe UI", 13, "bold"),
            fg="#FFFFFF",
            bg=COLOR_SIDEBAR
        ).pack(side="left")

        tk.Label(
            brand_frame,
            text=f"v{__version__} • OFFLINE CORE",
            font=("Segoe UI", 8, "bold"),
            fg="#10B981",  # Emerald green
            bg=COLOR_SIDEBAR
        ).pack(anchor="w", pady=(3, 0))

        # Divider line
        div = tk.Frame(self.sidebar, bg="#1E293B", height=1)
        div.pack(fill="x", padx=12, pady=(4, 12))

        # Sidebar Navigation List
        nav_container = tk.Frame(self.sidebar, bg=COLOR_SIDEBAR)
        nav_container.pack(fill="both", expand=True)

        for idx, (icon, title, _) in enumerate(self.nav_items_data):
            btn = NavItem(nav_container, icon, title, idx, self.switch_workspace)
            btn.pack(fill="x", pady=2)
            self.nav_buttons.append(btn)

        # Sidebar Footer
        sidebar_footer = tk.Frame(self.sidebar, bg=COLOR_SIDEBAR, padx=14, pady=12)
        sidebar_footer.pack(fill="x", side="bottom")
        tk.Label(
            sidebar_footer,
            text="Ctrl+1..0 switch tabs\nCtrl+Q exit application",
            font=("Segoe UI", 7),
            fg="#64748B",
            bg=COLOR_SIDEBAR,
            justify="left"
        ).pack(anchor="w")

        # 3. Right Content Area
        self.content_container = tk.Frame(shell, bg=COLOR_BG)
        self.content_container.pack(side="left", fill="both", expand=True)

        # Lazy / Modular Workspaces instantiation
        self.tab_dashboard = DashboardView(self.content_container)
        self.tab_organizer = OrganizerView(self.content_container)
        self.tab_renamer = RenamerView(self.content_container)
        self.tab_cleanup = CleanupView(self.content_container, open_doc_compare_cb=self.open_document_comparison)
        self.tab_search = SearchView(self.content_container)
        self.tab_compare = CompareView(self.content_container)
        self.tab_doc_compare = DocCompareView(self.content_container)
        self.tab_monitor = MonitorView(self.content_container)
        self.tab_history = HistoryView(self.content_container)
        self.tab_settings = SettingsView(self.content_container, on_save_callback=self._on_settings_saved)

        self.workspaces = [
            self.tab_dashboard,
            self.tab_organizer,
            self.tab_renamer,
            self.tab_cleanup,
            self.tab_search,
            self.tab_compare,
            self.tab_doc_compare,
            self.tab_monitor,
            self.tab_history,
            self.tab_settings,
        ]

        # 4. Global Bottom Status Bar
        status_bar = ttk.Frame(self.root, style="Status.TFrame", padding=(12, 4))
        status_bar.pack(fill="x", side="bottom")

        ttk.Label(
            status_bar,
            text="● Organix Engine Active  |  Offline First  |  Safety Invariants: Zero Overwrite & Recycle Bin Routing",
            style="Status.TLabel"
        ).pack(side="left")

        ttk.Label(
            status_bar,
            text="Windows x64 Standalone  |  ACID SQLite WAL",
            style="Status.TLabel"
        ).pack(side="right")

    def switch_workspace(self, index: int):
        if not (0 <= index < len(self.workspaces)):
            return

        # Hide current workspace
        for ws in self.workspaces:
            ws.pack_forget()

        # Update sidebar buttons
        for btn in self.nav_buttons:
            btn.set_active(btn.index == index)

        # Show target workspace
        self.workspaces[index].pack(fill="both", expand=True)
        self.current_workspace_index = index

    def open_document_comparison(self, path_a: Path | str, path_b: Path | str):
        """Switch to Document Compare workspace and load document pair."""
        self.switch_workspace(6)
        self.tab_doc_compare.load_pair(path_a, path_b)

    def _bind_shortcuts(self):
        for idx in range(len(self.workspaces)):
            key = (idx + 1) % 10  # 1..9, and 0 for the 10th tab
            self.root.bind(f"<Control-Key-{key}>", lambda e, i=idx: self.switch_workspace(i))
        self.root.bind("<Control-q>", lambda e: self._on_close())
        self.root.bind("<Control-Q>", lambda e: self._on_close())

    def _on_settings_saved(self, new_settings: AppSettings):
        self.settings = new_settings

    def _on_close(self):
        # Gracefully stop background folder monitoring thread
        try:
            if hasattr(self.tab_monitor, "service") and self.tab_monitor.service.is_running():
                self.tab_monitor.service.stop()
        except Exception:
            pass

        # Stop active workers
        for ws in self.workspaces:
            if hasattr(ws, "worker"):
                try:
                    ws.worker.stop()
                except Exception:
                    pass

        self.root.destroy()


def run_app():
    root = tk.Tk()
    app = OrganixApp(root)
    root.mainloop()


if __name__ == "__main__":
    run_app()
