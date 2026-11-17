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
