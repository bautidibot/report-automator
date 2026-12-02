import pandas as pd
import pytest

from report_automator.loader import EmptyFileError, UnsupportedFileError, load_table


def test_reads_single_column_csv(tmp_path):
    path = tmp_path / "one.csv"
    path.write_text("Monto\n10\n20\n", encoding="utf-8")
    assert load_table(path)["Monto"].tolist() == ["10", "20"]


def test_reads_semicolon_windows_encoded_csv(tmp_path):
    path = tmp_path / "latin.csv"
    path.write_bytes("Región;Monto\nÑandú;1.234,50\n".encode("cp1252"))
    df = load_table(path)
    assert list(df.columns) == ["Región", "Monto"]
    assert df.iloc[0].tolist() == ["Ñandú", "1.234,50"]


def test_empty_file_raises(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("")
    with pytest.raises(EmptyFileError):
        load_table(path)


def test_unsupported_extension_raises(tmp_path):
    path = tmp_path / "data.txt"
    path.write_text("a,b\n1,2\n")
    with pytest.raises(UnsupportedFileError):
        load_table(path)


def test_reads_xlsx_as_text(tmp_path):
    path = tmp_path / "data.xlsx"
    pd.DataFrame({"Fecha": pd.to_datetime(["2026-01-03"]), "Monto": [1234.5]}).to_excel(path, index=False)
    df = load_table(path)
    assert df["Monto"].tolist() == ["1234.5"]
