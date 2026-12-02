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

    # 1. Column names (made unique: "Monto" and "Monto ($)" -> "monto", "monto_2")
    new_names = _unique_names([normalize_column_name(col) for col in df.columns])
    renamed = zip(df.columns, new_names, strict=True)
    stats.renamed_columns = {str(old): new for old, new in renamed if str(old) != new}
    df.columns = new_names

    value_column = resolve_column(df, value_column)
    date_column = resolve_column(df, date_column) if date_column else None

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
        df[date_column] = parse_dates(df[date_column], dayfirst=dayfirst)
        before = len(df)
        df = df[df[date_column].notna()]
        stats.invalid_dates_removed = before - len(df)

    df = df.reset_index(drop=True)
    stats.rows_kept = len(df)
    return df, stats


ISO_DATE = re.compile(r"^\d{4}-\d{1,2}-\d{1,2}([ T].*)?$")


def parse_dates(values: pd.Series, dayfirst: bool = True) -> pd.Series:
    """Parse dates written in mixed formats; returns NaT for invalid values.

    ISO dates ("2026-01-03", or "2026-01-03 00:00:00" as Excel cells are read)
    are always year-month-day. ``dayfirst`` only applies to the other formats
    ("03/01/2026"), so Excel dates are not swapped.
    """
    text = values.astype("string").str.strip()
    result = pd.Series(pd.NaT, index=values.index, dtype="datetime64[ns]")
    is_iso = text.str.match(ISO_DATE.pattern).fillna(False).astype(bool)
    if is_iso.any():
        result[is_iso] = pd.to_datetime(text[is_iso], errors="coerce", format="ISO8601")
    other = ~is_iso & text.notna()
    if other.any():
        result[other] = pd.to_datetime(text[other], errors="coerce", dayfirst=dayfirst, format="mixed")
    return result


def resolve_column(df: pd.DataFrame, name: str) -> str:
    """Find a column by its original or normalized name."""
    if name in df.columns:
        return name
    normalized = normalize_column_name(name)
    if normalized in df.columns:
        return normalized
    raise KeyError(f"Column '{name}' not found. Available columns: {', '.join(map(str, df.columns))}")


def _unique_names(names: list[str]) -> list[str]:
    used: set[str] = set()
    result = []
    for name in names:
        candidate, i = name, 2
        while candidate in used:
            candidate, i = f"{name}_{i}", i + 1
        used.add(candidate)
        result.append(candidate)
    return result
