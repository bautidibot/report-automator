"""Command-line entry point.

Example:
    report-automator examples/sales_messy.csv --value amount --group-by region --date-column date
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from . import __version__
from .cleaner import clean_dataframe
from .loader import UnsupportedFileError, load_table
from .summarizer import summarize
from .writer import write_report

log = logging.getLogger("report_automator")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="report-automator",
        description="Clean a messy CSV/Excel export and generate a summarized Excel report.",
    )
    parser.add_argument("input", help="Path to the input .csv, .xlsx or .xls file")
    parser.add_argument("-o", "--output", help="Output .xlsx path (default: reports/<input>_report.xlsx)")
    parser.add_argument("--value", required=True, help="Numeric column to summarize (e.g. amount)")
    parser.add_argument("--group-by", help="Column to group totals by (e.g. region)")
    parser.add_argument("--date-column", help="Date column, used for the monthly breakdown")
    parser.add_argument(
        "--month-first",
        action="store_true",
        help="Read dates as MM/DD/YYYY instead of DD/MM/YYYY",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Show detailed logs")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s: %(message)s",
    )

    input_path = Path(args.input)
    output_path = Path(args.output) if args.output else Path("reports") / f"{input_path.stem}_report.xlsx"

    try:
        raw = load_table(input_path)
        log.debug("Loaded %d rows and columns %s", len(raw), list(raw.columns))

        clean, stats = clean_dataframe(
            raw, value_column=args.value, date_column=args.date_column, dayfirst=not args.month_first
        )
        summary = summarize(clean, args.value, group_by=args.group_by, date_column=args.date_column)
        write_report(output_path, clean, summary, stats, source_name=input_path.name, value_column=args.value)
    except (FileNotFoundError, UnsupportedFileError, KeyError) as exc:
        log.error(str(exc).strip("'\""))
        return 1

    removed = stats.rows_read - stats.rows_kept
    log.info("Read %d rows, kept %d (%d removed while cleaning)", stats.rows_read, stats.rows_kept, removed)
    log.info("Total %s: %s", args.value, f"{summary.kpis['Total']:,.2f}")
    log.info("Report written to %s", output_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
