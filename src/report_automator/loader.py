"""Load tabular data from CSV or Excel files."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

SUPPORTED_EXTENSIONS = {".csv", ".xlsx", ".xls"}


class UnsupportedFileError(ValueError):
    """Raised when the input file is not a CSV or Excel file."""


def load_table(path: str | Path) -> pd.DataFrame:
    """Read a CSV or Excel file into a DataFrame.

    Every column is read as text so that the cleaning step decides how to
    interpret numbers and dates (exports often mix formats like "1.234,50"
    and "1,234.50", which automatic type detection gets wrong).
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {path}")

    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFileError(
            f"Unsupported file type '{suffix}'. Use one of: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    if suffix == ".csv":
        # sep=None + python engine lets pandas sniff "," vs ";" separators.
        return pd.read_csv(
            path, sep=None, engine="python", dtype=str, keep_default_na=False, encoding="utf-8-sig"
        )
    return pd.read_excel(path, dtype=str, keep_default_na=False)
