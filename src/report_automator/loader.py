"""Load tabular data from CSV or Excel files."""

from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd

SUPPORTED_EXTENSIONS = {".csv", ".xlsx", ".xls"}
CSV_DELIMITERS = ",;\t|"
CSV_ENCODINGS = ("utf-8-sig", "cp1252", "latin-1")


class UnsupportedFileError(ValueError):
    """Raised when the input file is not a CSV or Excel file."""


class EmptyFileError(ValueError):
    """Raised when the input file has no data."""


def load_table(path: str | Path) -> pd.DataFrame:
    """Read a CSV or Excel file into a DataFrame.

    Every column is read as text so that the cleaning step decides how to
    interpret numbers and dates (exports often mix formats like "1.234,50"
    and "1,234.50", which automatic type detection gets wrong).
    """
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Input file not found: {path}")

    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFileError(
            f"Unsupported file type '{suffix}'. Use one of: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )
    if path.stat().st_size == 0:
        raise EmptyFileError(f"Input file is empty: {path}")

    df = _read_csv(path) if suffix == ".csv" else _read_excel(path)
    if df.columns.empty:
        raise EmptyFileError(f"Input file has no columns: {path}")
    return df


def _read_csv(path: Path) -> pd.DataFrame:
    text, encoding = _read_text(path)
    try:
        delimiter = csv.Sniffer().sniff(text[:20_000], delimiters=CSV_DELIMITERS).delimiter
    except csv.Error:
        # Single-column files (or very irregular ones): fall back to a comma.
        delimiter = ","
    try:
        return pd.read_csv(
            path,
            sep=delimiter,
            dtype=str,
            keep_default_na=False,
            encoding=encoding,
            skip_blank_lines=True,
        )
    except pd.errors.EmptyDataError as exc:
        raise EmptyFileError(f"Input file has no data: {path}") from exc


def _read_text(path: Path) -> tuple[str, str]:
    """Decode the file with the first encoding that works (UTF-8, then Windows/Latin-1)."""
    raw = path.read_bytes()
    for encoding in CSV_ENCODINGS:
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise UnsupportedFileError(f"Could not decode {path}")  # latin-1 never fails; kept for safety


def _read_excel(path: Path) -> pd.DataFrame:
    try:
        df = pd.read_excel(path, dtype=str, keep_default_na=False)
    except ImportError as exc:
        raise UnsupportedFileError(f"Missing dependency to read {path.suffix} files: {exc}") from exc
    except (ValueError, OSError) as exc:
        raise UnsupportedFileError(f"Could not read Excel file {path}: {exc}") from exc
    # Excel exports often carry columns with no header and no data.
    unnamed = [c for c in df.columns if str(c).startswith("Unnamed:") and not df[c].str.strip().any()]
    return df.drop(columns=unnamed)
