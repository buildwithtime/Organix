"""
FILE ORGANIZER V2.1
-------------------
Groups media/files by creator name and moves groups into creator-named folders.

Filename examples:
    royana7777_2026-10-19_Dequc0QIC7g_slide-01.jpg
    manya_arora24_2026-11-02_DfPv..._slide-02.mp4
    kashish_021_2026-10-23_De1f..._slide-03.png

Creator extraction:
    royana7777
    manya_arora24
    kashish_021

A folder is created when a creator has AT LEAST the configured number
of files. The default threshold is 5.

The program scans files directly inside the selected folder (not subfolders).
It supports all file extensions unless an extension filter is supplied.
Analysis is read-only. Files move only after the user confirms the plan.
Existing files are never overwritten.
"""

from __future__ import annotations

import re
import shutil
import tkinter as tk
from collections import defaultdict
from pathlib import Path
from tkinter import filedialog, messagebox, ttk


APP_TITLE = "File Organizer V2.2"


def creator_name(filename: str) -> str:
    """
    Extract the creator portion of a filename.

    The creator name ends immediately before a date marker such as
    _2026-10-19_ or a 10-digit ID marker such as _1734567890.
    Underscores inside creator names are preserved.
    """
    stem = Path(filename).stem

    date_match = re.search(r"_\d{4}-\d{2}-\d{2}(?=_|$)", stem)
    if date_match:
        name = stem[:date_match.start()]
    else:
        id_match = re.search(r"_\d{10}(?=_|$)", stem)
        name = stem[:id_match.start()] if id_match else stem

    # Keep normal creator handles intact; remove only surrounding spaces/dots.
    return name.strip(" ._") or "Unknown"


# Common surname endings help format concatenated lowercase handles such as
# "aashritamalhotra" as "Aashrita Malhotra". This is a convenience heuristic,
# not a guarantee for every username.
COMMON_SURNAME_ENDINGS = (
    "malhotra", "chopra", "kapoor", "khanna", "mehra", "panwar",
    "sharma", "verma", "varma", "gupta", "agarwal", "aggarwal",
    "singh", "kumar", "yadav", "chauhan", "rajput", "saxena",
    "srivastava", "mishra", "tiwari", "tripathi", "joshi", "rawat",
    "rana", "thakur", "arora", "bhatia", "sethi", "kohli",
    "desai", "patel", "shah", "reddy", "nair", "iyer", "menon",
)


def display_creator_name(raw_name: str) -> str:
    """Convert a creator handle into a readable folder/display name."""
    value = raw_name.strip(" ._")
    if not value:
        return "Unknown"

    # Separators and camel case provide reliable word boundaries.
    parts = [part for part in re.split(r"[._\-\s]+", value) if part]
    if len(parts) == 1:
        camel_parts = re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?=[A-Z][a-z]|\b)|\d+", value)
        if len(camel_parts) > 1:
            parts = camel_parts

    # Lowercase concatenated handles have no explicit word boundary.
    # Split a recognized surname suffix from the preceding given name.
    if len(parts) == 1 and parts[0].isalpha():
        lowered = parts[0].lower()
        for surname in sorted(COMMON_SURNAME_ENDINGS, key=len, reverse=True):
            if lowered.endswith(surname) and len(lowered) > len(surname) + 1:
                parts = [lowered[:-len(surname)], surname]
                break

    formatted = []
    for part in parts:
        if part.isdigit():
            formatted.append(part)
        else:
            formatted.append(part[:1].upper() + part[1:].lower())
    return " ".join(formatted) or "Unknown"


def safe_folder_name(name: str) -> str:
    """Replace characters Windows does not allow in folder names."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
    return cleaned.strip(" .") or "Unknown"


def unique_destination(path: Path) -> Path:
    """Avoid overwriting by adding (1), (2), etc. to a conflicting filename."""
    if not path.exists():
        return path

    number = 1
    while True:
        candidate = path.with_name(f"{path.stem} ({number}){path.suffix}")
        if not candidate.exists():
            return candidate
        number += 1


class FileOrganizerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("1050x650")
        self.root.minsize(820, 500)

        self.folder_var = tk.StringVar()
        self.threshold_var = tk.StringVar(value="5")
        self.extensions_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Select the folder containing your files.")
        self.plan: list[tuple[Path, Path, str]] = []

        self.build_ui()

    def build_ui(self):
        outer = ttk.Frame(self.root, padding=12)
        outer.pack(fill="both", expand=True)

        ttk.Label(
            outer, text="File Organizer V2.2 — Group by Creator",
            font=("Segoe UI", 16, "bold")
        ).pack(anchor="w", pady=(0, 10))

        folder_row = ttk.Frame(outer)
        folder_row.pack(fill="x", pady=5)
        ttk.Entry(folder_row, textvariable=self.folder_var).pack(
            side="left", fill="x", expand=True, padx=(0, 8)
        )
        ttk.Button(folder_row, text="Browse...", command=self.browse).pack(side="left")

        settings = ttk.LabelFrame(outer, text="Settings", padding=10)
        settings.pack(fill="x", pady=8)

        ttk.Label(settings, text="Minimum files per creator:").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Entry(settings, textvariable=self.threshold_var, width=8).grid(
            row=0, column=1, sticky="w", padx=(8, 20)
        )

        ttk.Label(settings, text="Extensions (optional):").grid(
            row=0, column=2, sticky="w"
        )
        ttk.Entry(settings, textvariable=self.extensions_var, width=28).grid(
            row=0, column=3, sticky="w", padx=8
        )
        ttk.Label(
            settings, text="Example: jpg, png, mp4  |  blank = all file types"
        ).grid(row=1, column=2, columnspan=2, sticky="w", padx=8, pady=(5, 0))

        actions = ttk.Frame(outer)
        actions.pack(fill="x", pady=8)
        ttk.Button(actions, text="1. Analyze / Preview", command=self.analyze).pack(
            side="left", padx=(0, 8)
        )
        self.move_button = ttk.Button(
            actions, text="2. Move Files into Creator Folders",
            command=self.move_files, state="disabled"
        )
        self.move_button.pack(side="left")

        # Put the preview in a dedicated frame with BOTH scrollbars.
        # Grid geometry keeps the scrollbars attached to the table as it resizes.
        preview_frame = ttk.Frame(outer)
        preview_frame.pack(fill="both", expand=True, pady=5)

        columns = ("creator", "count", "filename", "destination")
        self.table = ttk.Treeview(
            preview_frame, columns=columns, show="headings", height=16
        )
        headings = {
            "creator": "Creator name",
            "count": "Group size",
            "filename": "File name",
            "destination": "Destination folder",
        }
        widths = {"creator": 190, "count": 90, "filename": 430, "destination": 440}
        for col in columns:
            self.table.heading(col, text=headings[col])
            self.table.column(col, width=widths[col], minwidth=90, stretch=False, anchor="w")

        vertical_scroll = ttk.Scrollbar(
            preview_frame, orient="vertical", command=self.table.yview
        )
        horizontal_scroll = ttk.Scrollbar(
            preview_frame, orient="horizontal", command=self.table.xview
        )
        self.table.configure(
            yscrollcommand=vertical_scroll.set,
            xscrollcommand=horizontal_scroll.set,
        )

        self.table.grid(row=0, column=0, sticky="nsew")
        vertical_scroll.grid(row=0, column=1, sticky="ns")
        horizontal_scroll.grid(row=1, column=0, sticky="ew")
        preview_frame.rowconfigure(0, weight=1)
        preview_frame.columnconfigure(0, weight=1)

        ttk.Label(outer, textvariable=self.status_var).pack(anchor="w", pady=(5, 0))

    def browse(self):
        selected = filedialog.askdirectory(title="Select folder containing files")
        if selected:
            self.folder_var.set(selected)
            self.plan.clear()
            self.move_button.config(state="disabled")
            self.clear_table()

    def clear_table(self):
        for item in self.table.get_children():
            self.table.delete(item)

    def allowed_extensions(self) -> set[str]:
        raw = self.extensions_var.get().strip().lower()
        if not raw:
            return set()
        values = re.split(r"[,;\s]+", raw)
        return {
            value if value.startswith(".") else "." + value
            for value in values if value
        }

    def analyze(self):
        folder_text = self.folder_var.get().strip()
        folder = Path(folder_text) if folder_text else None

        if folder is None or not folder.is_dir():
            messagebox.showerror("Folder required", "Please select a valid folder.")
            return

        try:
            threshold = int(self.threshold_var.get())
            if threshold < 1:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Invalid threshold", "Enter a whole number of 1 or greater."
            )
            return

        extensions = self.allowed_extensions()
        groups: dict[str, list[Path]] = defaultdict(list)

        # Deliberately scan only files directly in the selected folder.
        # This prevents already-created creator folders from being scanned again.
        try:
            for path in folder.iterdir():
                if not path.is_file() or path.is_symlink():
                    continue
                if extensions and path.suffix.lower() not in extensions:
                    continue
                groups[creator_name(path.name)].append(path)
        except OSError as exc:
            messagebox.showerror("Scan failed", str(exc))
            return

        qualifying = {
            creator: files for creator, files in groups.items()
            if len(files) >= threshold
        }

        self.plan.clear()
        self.clear_table()

        for creator, files in sorted(qualifying.items(), key=lambda pair: pair[0].lower()):
            readable_name = display_creator_name(creator)
            destination_folder = folder / safe_folder_name(readable_name)
            for source in sorted(files, key=lambda p: p.name.lower()):
                destination = unique_destination(destination_folder / source.name)
                self.plan.append((source, destination, readable_name))
                self.table.insert(
                    "", "end",
                    values=(readable_name, len(files), source.name, str(destination_folder))
                )

        total_scanned = sum(len(files) for files in groups.values())
        total_planned = len(self.plan)
        self.status_var.set(
            f"Scanned {total_scanned} files | Found {len(groups)} creator groups | "
            f"{len(qualifying)} groups meet threshold | {total_planned} files ready to move."
        )

        self.move_button.config(state="normal" if self.plan else "disabled")

        if not self.plan:
            messagebox.showinfo(
                "Analysis complete",
                f"No creator has {threshold} or more matching files.\n"
                "No files were changed."
            )

    def move_files(self):
        if not self.plan:
            return

        folder = Path(self.folder_var.get().strip())
        confirmation = messagebox.askyesno(
            "Confirm file move",
            f"Move {len(self.plan)} file(s) into creator-named folders inside:\n\n"
            f"{folder}\n\n"
            "Existing files will not be overwritten. Continue?"
        )
        if not confirmation:
            return

        moved = 0
        failed = []

        for source, planned_destination, creator in self.plan:
            try:
                if not source.exists() or not source.is_file():
                    failed.append(f"{source.name}: source file no longer exists")
                    continue

                planned_destination.parent.mkdir(parents=True, exist_ok=True)
                destination = unique_destination(planned_destination)
                shutil.move(str(source), str(destination))
                moved += 1
            except Exception as exc:
                failed.append(f"{source.name}: {exc}")

        self.plan.clear()
        self.move_button.config(state="disabled")
        self.clear_table()

        summary = f"Moved {moved} file(s)."
        if failed:
            summary += f" {len(failed)} file(s) could not be moved."
            messagebox.showwarning("Move finished with issues", summary + "\n\n" + "\n".join(failed[:15]))
        else:
            messagebox.showinfo("Move complete", summary)

        self.status_var.set(summary + " Run Analyze again to check remaining files.")


def main():
    root = tk.Tk()
    FileOrganizerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
