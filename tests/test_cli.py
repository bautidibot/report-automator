from pathlib import Path

import pytest
from openpyxl import load_workbook

from report_automator.cli import main

EXAMPLE = Path(__file__).parent.parent / "examples" / "sales_messy.csv"


def test_end_to_end_report(tmp_path):
    output = tmp_path / "report.xlsx"

    exit_code = main(
        [
            str(EXAMPLE),
            "-o",
            str(output),
            "--value",
            "Monto",
            "--group-by",
            "Región",
            "--date-column",
            "Fecha de Venta",
        ]
    )

    assert exit_code == 0
    wb = load_workbook(output)
    assert wb.sheetnames == ["Summary", "By group", "By month", "Clean data"]

    summary = {row[0]: row[1] for row in wb["Summary"].iter_rows(min_row=6, values_only=True) if row[0]}
    assert summary["Rows read"] == 22
    assert summary["Rows in report"] == 17
    assert summary["Total"] == pytest.approx(10399.04)

    assert wb["By group"]["A2"].value == "Montevideo"  # biggest region first
    assert len(wb["By group"]._charts) == 1


def test_missing_file_returns_error_code(tmp_path):
    assert main([str(tmp_path / "nope.csv"), "--value", "amount"]) == 1


def test_wrong_column_returns_error_code(tmp_path):
    assert main([str(EXAMPLE), "-o", str(tmp_path / "r.xlsx"), "--value", "precio"]) == 1


def test_iso_dates_and_text_formulas_are_kept_safe(tmp_path):
    source = tmp_path / "in.csv"
    source.write_text("Fecha,Monto,Cliente\n2026-01-03,10,=1+1\n", encoding="utf-8")
    output = tmp_path / "out.xlsx"

    assert main([str(source), "-o", str(output), "--value", "Monto", "--date-column", "Fecha"]) == 0

    wb = load_workbook(output)
    assert wb["By month"]["A2"].value == "2026-01"
    cell = wb["Clean data"]["C2"]
    assert cell.value == "=1+1" and cell.data_type == "s"  # stored as text, not a formula


def test_group_by_unknown_column_returns_error_code(tmp_path):
    args = [str(EXAMPLE), "-o", str(tmp_path / "r.xlsx"), "--value", "Monto", "--group-by", "pais"]
    assert main(args) == 1


def test_empty_file_returns_error_code(tmp_path):
    empty = tmp_path / "empty.csv"
    empty.write_text("")
    assert main([str(empty), "--value", "Monto"]) == 1
