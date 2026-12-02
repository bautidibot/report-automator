"""Write the final Excel report: summary, breakdowns, charts and clean data."""

from __future__ import annotations

import math
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from .cleaner import CleaningStats, resolve_column
from .summarizer import Summary

HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(bold=True, color="FFFFFF")
TITLE_FONT = Font(bold=True, size=14)
MONEY_FORMAT = "#,##0.00"
PERCENT_FORMAT = "0.0%"


def write_report(
    path: str | Path,
    clean_df: pd.DataFrame,
    summary: Summary,
    stats: CleaningStats,
    source_name: str,
    value_column: str | None = None,
) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    _write_summary_sheet(wb.active, summary, stats, source_name)

    if summary.by_group is not None:
        ws = wb.create_sheet("By group")
        _write_table(ws, summary.by_group, money_cols={"total", "average"}, percent_cols={"share"})
        _add_bar_chart(ws, rows=len(summary.by_group))

    if summary.by_month is not None:
        ws = wb.create_sheet("By month")
        _write_table(ws, summary.by_month, money_cols={"total"}, percent_cols={"change_vs_prev"})
        _add_line_chart(ws, rows=len(summary.by_month))

    ws = wb.create_sheet("Clean data")
    money = {resolve_column(clean_df, value_column)} if value_column else set()
    _write_table(ws, clean_df, money_cols=money, percent_cols=set())

    wb.save(path)
    return path


def _write_summary_sheet(ws: Worksheet, summary: Summary, stats: CleaningStats, source_name: str) -> None:
    ws.title = "Summary"
    ws["A1"] = "Automated report"
    ws["A1"].font = TITLE_FONT
    ws["A2"] = f"Source: {source_name}"
    ws["A3"] = f"Generated: {datetime.now():%Y-%m-%d %H:%M}"

    row = 5
    row = _key_value_block(ws, row, "Key figures", summary.kpis, money=True)
    row += 1
    quality = {
        "Rows read": stats.rows_read,
        "Empty rows removed": stats.empty_rows_removed,
        "Duplicates removed": stats.duplicates_removed,
        "Invalid amounts removed": stats.invalid_values_removed,
        "Invalid dates removed": stats.invalid_dates_removed,
        "Rows in report": stats.rows_kept,
    }
    _key_value_block(ws, row, "Data quality", quality, money=False)

    ws.column_dimensions["A"].width = 28
    ws.column_dimensions["B"].width = 18


def _key_value_block(ws: Worksheet, row: int, title: str, data: dict, money: bool) -> int:
    ws.cell(row=row, column=1, value=title).font = Font(bold=True, size=12)
    row += 1
    for key, value in data.items():
        ws.cell(row=row, column=1, value=key)
        cell = ws.cell(row=row, column=2, value=value)
        if money and key != "Records":
            cell.number_format = MONEY_FORMAT
        row += 1
    return row


def _write_table(ws: Worksheet, df: pd.DataFrame, money_cols: set[str], percent_cols: set[str]) -> None:
    for col_idx, name in enumerate(df.columns, start=1):
        cell = ws.cell(row=1, column=col_idx, value=name)
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
        cell.alignment = Alignment(horizontal="center")

    for row_idx, record in enumerate(df.itertuples(index=False), start=2):
        for col_idx, value in enumerate(record, start=1):
            value = _excel_value(value)
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            if isinstance(value, str) and value.startswith("="):
                cell.data_type = "s"  # store as text, never as a formula
            name = df.columns[col_idx - 1]
            if name in money_cols:
                cell.number_format = MONEY_FORMAT
            elif name in percent_cols:
                cell.number_format = PERCENT_FORMAT
            elif isinstance(value, datetime):
                cell.number_format = "yyyy-mm-dd"

    for col_idx, name in enumerate(df.columns, start=1):
        longest = max([len(str(name))] + [len(str(v)) for v in df.iloc[:200, col_idx - 1].tolist()])
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(longest + 2, 10), 40)
    ws.freeze_panes = "A2"


def _excel_value(value):
    """Convert a pandas value into something openpyxl can store safely."""
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, pd.Timestamp):
        return (value.tz_localize(None) if value.tzinfo else value).to_pydatetime()
    if isinstance(value, str):
        return ILLEGAL_CHARACTERS_RE.sub("", value)  # control characters break the file
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if value is None or pd.isna(value):
        return None
    return value


def _add_bar_chart(ws: Worksheet, rows: int) -> None:
    if rows == 0:
        return
    chart = BarChart()
    chart.title = "Total by group"
    chart.legend = None
    chart.add_data(Reference(ws, min_col=2, min_row=1, max_row=rows + 1), titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=1, min_row=2, max_row=rows + 1))
    _show_axes(chart)
    ws.add_chart(chart, "G2")


def _add_line_chart(ws: Worksheet, rows: int) -> None:
    if rows == 0:
        return
    chart = LineChart()
    chart.title = "Total by month"
    chart.legend = None
    chart.add_data(Reference(ws, min_col=2, min_row=1, max_row=rows + 1), titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=1, min_row=2, max_row=rows + 1))
    for series in chart.series:
        series.smooth = False
    _show_axes(chart)
    ws.add_chart(chart, "F2")


def _show_axes(chart) -> None:
    # openpyxl >= 3.1 hides chart axes in Excel unless told otherwise.
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    chart.height, chart.width = 8, 16
