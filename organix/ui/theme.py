"""
Organix Modern Windows Desktop Theme & Style System.
Provides a unified visual palette, typography, card containers, and styled widgets.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

# Modern Windows Desktop Palette (Fluent-inspired clean light/slate theme)
COLOR_BG = "#F8FAFC"           # Slate-50 window background
COLOR_SURFACE = "#FFFFFF"      # Pure white card/panel surface
COLOR_SIDEBAR = "#0F172A"      # Slate-900 dark modern sidebar
COLOR_SIDEBAR_HOVER = "#1E293B"# Slate-800 sidebar item hover
COLOR_SIDEBAR_ACTIVE = "#2563EB"# Blue-600 active accent indicator
COLOR_TEXT_MAIN = "#0F172A"    # Slate-900 primary text
COLOR_TEXT_MUTED = "#64748B"   # Slate-500 secondary/muted text
COLOR_BORDER = "#E2E8F0"       # Slate-200 card borders
COLOR_ACCENT = "#2563EB"       # Blue-600 primary action
COLOR_ACCENT_HOVER = "#1D4ED8" # Blue-700 primary hover
COLOR_SUCCESS = "#10B981"      # Emerald-500 success
COLOR_WARNING = "#F59E0B"      # Amber-500 warning
COLOR_DANGER = "#EF4444"       # Red-500 danger/delete
COLOR_DANGER_BG = "#FEF2F2"    # Red-50 danger background


def apply_theme(root: tk.Tk) -> None:
    """Configure modern ttk styles and typography."""
    root.configure(bg=COLOR_BG)
    style = ttk.Style(root)

    # Use 'clam' for predictable modern widget styling across all Windows builds
    available = style.theme_names()
    if "clam" in available:
        style.theme_use("clam")

    # Base typography
    style.configure(".", font=("Segoe UI", 9), background=COLOR_BG, foreground=COLOR_TEXT_MAIN)
    style.configure("TFrame", background=COLOR_BG)
    style.configure("Surface.TFrame", background=COLOR_SURFACE)
    style.configure("Sidebar.TFrame", background=COLOR_SIDEBAR)

    # Labels
    style.configure("PageTitle.TLabel", font=("Segoe UI", 16, "bold"), foreground=COLOR_TEXT_MAIN, background=COLOR_BG)
    style.configure("PageSubtitle.TLabel", font=("Segoe UI", 9), foreground=COLOR_TEXT_MUTED, background=COLOR_BG)
    style.configure("CardTitle.TLabel", font=("Segoe UI", 10, "bold"), foreground=COLOR_TEXT_MAIN, background=COLOR_SURFACE)
    style.configure("Muted.TLabel", font=("Segoe UI", 8), foreground=COLOR_TEXT_MUTED, background=COLOR_SURFACE)

    # KPI Stat Cards
    style.configure("KpiValue.TLabel", font=("Segoe UI", 16, "bold"), foreground=COLOR_ACCENT, background=COLOR_SURFACE)
    style.configure("KpiLabel.TLabel", font=("Segoe UI", 8, "bold"), foreground=COLOR_TEXT_MUTED, background=COLOR_SURFACE)

    # Card / LabelFrame
    style.configure("Card.TLabelframe", background=COLOR_SURFACE, relief="solid", borderwidth=1, bordercolor=COLOR_BORDER)
    style.configure("Card.TLabelframe.Label", font=("Segoe UI", 9, "bold"), foreground=COLOR_TEXT_MAIN, background=COLOR_SURFACE)

    # Buttons
    style.configure("TButton", font=("Segoe UI", 9), padding=(10, 5), relief="flat")
    
    # Primary Accent Button
    style.configure(
        "Primary.TButton",
        font=("Segoe UI", 9, "bold"),
        foreground="#FFFFFF",
        background=COLOR_ACCENT,
        padding=(14, 6),
        relief="flat"
    )
    style.map(
        "Primary.TButton",
        background=[("active", COLOR_ACCENT_HOVER), ("disabled", "#94A3B8")],
        foreground=[("disabled", "#F1F5F9")]
    )

    # Danger / Destructive Button
    style.configure(
        "Danger.TButton",
        font=("Segoe UI", 9, "bold"),
        foreground="#FFFFFF",
        background=COLOR_DANGER,
        padding=(12, 5),
        relief="flat"
    )
    style.map(
        "Danger.TButton",
        background=[("active", "#DC2626"), ("disabled", "#FCA5A5")]
    )

    # Treeview modern table styling
    style.configure(
        "Treeview",
        font=("Segoe UI", 9),
        rowheight=26,
        background=COLOR_SURFACE,
        fieldbackground=COLOR_SURFACE,
        foreground=COLOR_TEXT_MAIN,
        borderwidth=1,
        relief="solid"
    )
    style.configure(
        "Treeview.Heading",
        font=("Segoe UI", 9, "bold"),
        background="#F1F5F9",
        foreground="#334155",
        relief="flat",
        padding=(6, 4)
    )
    style.map("Treeview", background=[("selected", "#DBEAFE")], foreground=[("selected", "#1E3A8A")])

    # Status Bar
    style.configure("Status.TFrame", background="#F1F5F9", relief="flat")
    style.configure("Status.TLabel", font=("Segoe UI", 8), foreground="#475569", background="#F1F5F9")
    style.configure("StatusActive.TLabel", font=("Segoe UI", 8, "bold"), foreground=COLOR_ACCENT, background="#F1F5F9")


def create_card_frame(parent: ttk.Widget, padding: int = 12) -> ttk.Frame:
    """Creates a modern rounded/bordered card container with clean surface background."""
    card = ttk.Frame(parent, style="Surface.TFrame", padding=padding)
    return card
