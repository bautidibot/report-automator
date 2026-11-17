"""Clean messy tabular data: column names, blanks, duplicates, numbers and dates."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

import numpy as np
import pandas as pd


@dataclass
class CleaningStats:
    """What the cleaning step changed, so the report can show data quality."""

    rows_read: int = 0
    empty_rows_removed: int = 0
    duplicates_removed: int = 0
    invalid_values_removed: int = 0
    invalid_dates_removed: int = 0
    rows_kept: int = 0
    renamed_columns: dict[str, str] = field(default_factory=dict)


def normalize_column_name(name: str) -> str:
    """'  Fecha de Venta ' -> 'fecha_de_venta'. Removes accents and symbols."""
    text = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^0-9a-zA-Z]+", "_", text.strip().lower())
    return text.strip("_") or "column"


def parse_number(value: object) -> float:
    """Parse numbers written in different regional formats.

    Handles "1234.5", "1,234.50", "1.234,50", "$ 1.234", "(200)" (negative),
    "-15%" and similar. Returns NaN when the value is not a number.
    """
    if value is None:
        return np.nan
    if isinstance(value, (int, float, np.integer, np.floating)):
        return float(value)

    text = str(value).strip()
    if not text:
        return np.nan

    negative = text.startswith("(") and text.endswith(")")
    text = re.sub(r"[^0-9,.\-]", "", text)  # drop currency symbols, spaces, %
    if negative:
        text = "-" + text.lstrip("-")
    if not re.search(r"\d", text):
        return np.nan

    has_comma, has_dot = "," in text, "." in text
    if has_comma and has_dot:
        # The separator that appears last is the decimal one.
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif has_comma:
        # "1,5" -> decimal; "1,234" or "1,234,567" -> thousands.
        if re.fullmatch(r"-?\d{1,3}(,\d{3})+", text):
            text = text.replace(",", "")
        else:
            text = text.replace(",", ".")
    elif has_dot and re.fullmatch(r"-?\d{1,3}(\.\d{3}){2,}", text):
        # "1.234.567" can only be thousands separators.
        text = text.replace(".", "")

    try:
        return float(text)
    except ValueError:
        return np.nan


def clean_dataframe(
    df: pd.DataFrame,
    value_column: str,
    date_column: str | None = None,
    dayfirst: bool = True,
) -> tuple[pd.DataFrame, CleaningStats]:
    """Return a cleaned copy of ``df`` plus statistics about what changed.

    ``value_column`` and ``date_column`` can be given with the original or the
    normalized column name ("Monto" or "monto").
    """
    stats = CleaningStats(rows_read=len(df))
    df = df.copy()

    # 1. Column names
    new_names = {col: normalize_column_name(col) for col in df.columns}
    stats.renamed_columns = {old: new for old, new in new_names.items() if old != new}
    df = df.rename(columns=new_names)

    value_column = _resolve_column(df, value_column)
    date_column = _resolve_column(df, date_column) if date_column else None

    # 2. Trim text and treat blanks as missing
    for col in df.columns:
        df[col] = df[col].map(lambda v: v.strip() if isinstance(v, str) else v)
        df[col] = df[col].replace("", np.nan)

    # 3. Fully empty rows
    before = len(df)
    df = df.dropna(how="all")
    stats.empty_rows_removed = before - len(df)

    # 4. Exact duplicates
    before = len(df)
    df = df.drop_duplicates()
    stats.duplicates_removed = before - len(df)

    # 5. Numbers
    df[value_column] = df[value_column].map(parse_number).astype(float)
    before = len(df)
    df = df[df[value_column].notna()]
    stats.invalid_values_removed = before - len(df)

    # 6. Dates
    if date_column:
        df[date_column] = pd.to_datetime(df[date_column], errors="coerce", dayfirst=dayfirst, format="mixed")
        before = len(df)
        df = df[df[date_column].notna()]
        stats.invalid_dates_removed = before - len(df)

    df = df.reset_index(drop=True)
    stats.rows_kept = len(df)
    return df, stats


def _resolve_column(df: pd.DataFrame, name: str) -> str:
    normalized = normalize_column_name(name)
    if normalized in df.columns:
        return normalized
    raise KeyError(f"Column '{name}' not found. Available columns: {', '.join(df.columns)}")
