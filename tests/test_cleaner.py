import math

import pandas as pd
import pytest

from report_automator.cleaner import clean_dataframe, normalize_column_name, parse_number


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1234.5", 1234.5),
        ("1,234.50", 1234.5),
        ("1.234,50", 1234.5),
        ("$ 1.250,00", 1250.0),
        ("25,90", 25.9),
        ("1,234", 1234.0),
        ("1.234.567", 1234567.0),
        ("(200)", -200.0),
        ("-15%", -15.0),
        (42, 42.0),
    ],
)
def test_parse_number_handles_regional_formats(raw, expected):
    assert parse_number(raw) == pytest.approx(expected)


@pytest.mark.parametrize("raw", ["", "n/a", "abc", None])
def test_parse_number_returns_nan_for_non_numbers(raw):
    assert math.isnan(parse_number(raw))


def test_normalize_column_name_removes_accents_and_spaces():
    assert normalize_column_name("  Fecha de Venta ") == "fecha_de_venta"
    assert normalize_column_name("Región ") == "region"
    assert normalize_column_name("Monto ($)") == "monto"


def test_clean_dataframe_removes_bad_rows_and_reports_stats():
    raw = pd.DataFrame(
        {
            "Fecha": ["01/02/2026", "01/02/2026", "", "no es fecha", "05/02/2026", "06/02/2026"],
            "Región ": ["Montevideo", "Montevideo", "", "Salto", " Colonia ", "Rivera"],
            "Monto": ["1.000,50", "1.000,50", "", "10", "200", "n/a"],
        }
    )

    clean, stats = clean_dataframe(raw, value_column="Monto", date_column="Fecha")

    assert list(clean.columns) == ["fecha", "region", "monto"]
    assert stats.rows_read == 6
    assert stats.empty_rows_removed == 1
    assert stats.duplicates_removed == 1
    assert stats.invalid_values_removed == 1
    assert stats.invalid_dates_removed == 1
    assert stats.rows_kept == 2
    assert clean["monto"].tolist() == [1000.5, 200.0]
    assert clean["region"].tolist() == ["Montevideo", "Colonia"]
    assert clean["fecha"].iloc[0] == pd.Timestamp(2026, 2, 1)  # day first by default


def test_clean_dataframe_unknown_column_raises_helpful_error():
    raw = pd.DataFrame({"a": ["1"]})
    with pytest.raises(KeyError, match="Available columns: a"):
        clean_dataframe(raw, value_column="amount")


def test_iso_dates_are_not_swapped_by_dayfirst():
    # Excel date cells are read as "2026-01-03 00:00:00"; they must stay January 3rd.
    raw = pd.DataFrame({"Fecha": ["2026-01-03 00:00:00", "05/02/2026"], "Monto": ["1", "2"]})
    clean, _ = clean_dataframe(raw, value_column="Monto", date_column="Fecha")
    assert clean["fecha"].tolist() == [pd.Timestamp(2026, 1, 3), pd.Timestamp(2026, 2, 5)]


def test_duplicate_column_names_are_made_unique():
    raw = pd.DataFrame([["1", "2"]], columns=["Monto", "Monto ($)"])
    clean, _ = clean_dataframe(raw, value_column="Monto")
    assert list(clean.columns) == ["monto", "monto_2"]
