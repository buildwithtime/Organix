"""
Reporting and Export engine: Generates structured CSV and styled Excel (.xlsx) workbooks.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Optional


def export_to_csv(filepath: Path | str, headers: list[str], rows: list[list[Any]]) -> Path:
    """Export tabular data to standard CSV format."""
    out_path = Path(filepath).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(rows)

    return out_path


def export_to_excel(
    filepath: Path | str,
    sheets: dict[str, tuple[list[str], list[list[Any]]]],
    title_meta: str = "Organix Report"
) -> Path:
    """
    Export multi-sheet tabular data to styled Microsoft Excel (.xlsx) format using openpyxl.
    Applies brand styling: navy header fills, white bold text, auto-fit columns, auto-filter.
    """
    out_path = Path(filepath).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        import openpyxl
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        from openpyxl.utils import get_column_letter

        wb = openpyxl.Workbook()
        # Remove default sheet
        wb.remove(wb.active)

        header_font = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="1A237E", end_color="1A237E", fill_type="solid")
        cell_font = Font(name="Segoe UI", size=9)
        thin_border = Border(
            left=Side(style="thin", color="E0E0E0"),
            right=Side(style="thin", color="E0E0E0"),
            top=Side(style="thin", color="E0E0E0"),
            bottom=Side(style="thin", color="E0E0E0"),
        )

        for sheet_name, (headers, rows) in sheets.items():
            ws = wb.create_sheet(title=sheet_name[:31])  # Excel 31-char sheet name limit
            ws.views.sheetView[0].showGridLines = True

            # Write header
            ws.append(headers)
            for col_idx in range(1, len(headers) + 1):
                cell = ws.cell(row=1, column=col_idx)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = Alignment(horizontal="center", vertical="center")

            # Write rows
            for row_data in rows:
                ws.append(row_data)

            # Style data cells and auto-adjust column width
            for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=1, max_col=len(headers)):
                for cell in row:
                    cell.font = cell_font
                    cell.border = thin_border

            # Auto-fit columns
            for col in ws.columns:
                max_len = 0
                col_letter = get_column_letter(col[0].column)
                for cell in col:
                    val_str = str(cell.value or "")
                    if len(val_str) > max_len:
                        max_len = len(val_str)
                ws.column_dimensions[col_letter].width = min(max(max_len + 3, 10), 60)

            # Enable auto-filter
            if ws.max_row > 1:
                ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{ws.max_row}"

        wb.save(str(out_path))
        return out_path

    except ImportError:
        # Fallback to CSV if openpyxl is not available
        csv_fallback = out_path.with_suffix(".csv")
        first_sheet_headers, first_sheet_rows = next(iter(sheets.values()))
        return export_to_csv(csv_fallback, first_sheet_headers, first_sheet_rows)


class ReportExporter:
    """
    High-level export builders for all Organix workspaces.
    """

    @staticmethod
    def export_storage_dashboard(report, output_path: Path | str) -> Path:
        out = Path(output_path)
        # Sheets: Summary, Categories, Top Extensions, Largest Files
        cat_rows = [
            [c.name, c.file_count, f"{c.percentage_count:.1f}%", c.formatted_size, f"{c.percentage_bytes:.1f}%"]
            for c in report.categories
        ]
        ext_rows = [
            [e.extension, e.category, e.file_count, e.formatted_size, f"{e.percentage_bytes:.1f}%"]
            for e in report.top_extensions
        ]
        large_rows = [
            [idx, f.name, f.formatted_size, f.category, f.extension, str(f.path.parent), f.formatted_mtime]
            for idx, f in enumerate(report.scan_result.largest_files, 1)
        ]

        sheets = {
            "Categories": (["Category", "File Count", "% Files", "Total Size", "% Storage"], cat_rows),
            "Top Extensions": (["Extension", "Category", "File Count", "Total Size", "% Storage"], ext_rows),
            "Largest Files": (["#", "File Name", "Size", "Category", "Ext", "Directory", "Last Modified"], large_rows),
        }

        if out.suffix.lower() == ".csv":
            return export_to_csv(out, sheets["Categories"][0], sheets["Categories"][1])
        return export_to_excel(out, sheets, title_meta="Organix Storage Report")

    @staticmethod
    def export_duplicate_report(groups, output_path: Path | str) -> Path:
        out = Path(output_path)
        rows = []
        for g_idx, g in enumerate(groups, 1):
            for p in g.files:
                rows.append([f"Set #{g_idx}", g.formatted_size, p.name, str(p.parent), g.full_hash[:16]])

        headers = ["Duplicate Group", "File Size", "Filename", "Directory Path", "Hash Fingerprint"]
        if out.suffix.lower() == ".csv":
            return export_to_csv(out, headers, rows)
        return export_to_excel(out, {"Duplicates": (headers, rows)})

    @staticmethod
    def export_comparison_report(report, output_path: Path | str) -> Path:
        out = Path(output_path)
        rows = [
            [str(it.relative_path), it.status.value, it.formatted_size_a, it.formatted_size_b]
            for it in report.items
        ]
        headers = ["Relative File Path", "Status", f"Size in A ({report.folder_a.name})", f"Size in B ({report.folder_b.name})"]
        if out.suffix.lower() == ".csv":
            return export_to_csv(out, headers, rows)
        return export_to_excel(out, {"Folder Comparison": (headers, rows)})
