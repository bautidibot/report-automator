# report-automator

![CI](https://github.com/bautidibot/report-automator/actions/workflows/ci.yml/badge.svg)

A command-line tool that turns a messy CSV or Excel export into a clean, summarized Excel report, in one command.

Many teams still fix exported spreadsheets by hand every week. They trim spaces, delete duplicates, fix numbers written as `1.234,50` or `$1,234.50`, and build the same pivot tables. This tool automates that work and records what it changed, so the result can be checked.

## What it does

1. **Loads** `.csv` (comma, semicolon, tab or `|` separated; UTF-8 or Windows/Latin-1 encoded), `.xlsx` or `.xls` files.
2. **Cleans** the data:
   - normalizes column names (`" Fecha de Venta "` → `fecha_de_venta`), making repeated names unique (`monto`, `monto_2`)
   - trims text and treats blank cells as missing
   - removes empty rows and exact duplicates
   - parses amounts in different regional formats (`1.234,50`, `1,234.50`, `$ 1.250`, `(200)`)
   - parses dates (day-first by default; ISO dates such as Excel date cells are always year-month-day) and drops rows with invalid ones
3. **Summarizes**: key figures, totals per group (with share of total) and totals per month (with change vs. the previous month).
4. **Writes** an Excel report (text that looks like a formula, e.g. `=1+1`, is stored as plain text) with four sheets: `Summary` (key figures and a data-quality log), `By group` (with a bar chart), `By month` (with a line chart) and `Clean data`.

## Quick start

```bash
git clone https://github.com/bautidibot/report-automator.git
cd report-automator
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

report-automator examples/sales_messy.csv \
  --value Monto --group-by Región --date-column "Fecha de Venta"
```

Output:

```
INFO: Read 22 rows, kept 17 (5 removed while cleaning)
INFO: Total Monto: 10,399.04
INFO: Report written to reports/sales_messy_report.xlsx
```

### Options

| Option | Description |
|---|---|
| `input` | Path to the `.csv`, `.xlsx` or `.xls` file |
| `--value` | Numeric column to summarize (required) |
| `--group-by` | Column to group totals by |
| `--date-column` | Date column for the monthly breakdown |
| `-o, --output` | Output path (default: `reports/<input>_report.xlsx`) |
| `--month-first` | Read dates as MM/DD/YYYY instead of DD/MM/YYYY |
| `-v, --verbose` | Detailed logs |

Column names can be written as they appear in the file (`"Región"`) or in normalized form (`region`).

Errors (missing file, empty file, unknown column, report open in Excel, ...) are shown as a one-line message and the command exits with code 1. Use `-v` to see the full details.

### With Docker

```bash
docker build -t report-automator .
docker run --rm -v "$PWD/examples:/data" report-automator \
  /data/sales_messy.csv --value Monto --group-by Región \
  --date-column "Fecha de Venta" -o /data/report.xlsx
```

## Project structure

```
src/report_automator/
├── loader.py      # reads CSV/Excel (everything as text, so cleaning decides the types)
├── cleaner.py     # column names, blanks, duplicates, number and date parsing
├── summarizer.py  # KPIs, totals by group and by month
├── writer.py      # formatted Excel report with charts (openpyxl)
└── cli.py         # command-line interface (argparse)
tests/             # pytest unit and end-to-end tests
.github/workflows/ # CI: lint, tests on Python 3.10 and 3.12, Docker build
```

## Development

```bash
pytest            # run the tests
ruff check .      # lint
ruff format .     # format
```

Every push runs the GitHub Actions pipeline, which lints the code, runs the tests on two Python versions, generates a sample report (downloadable as a build artifact) and builds and runs the Docker image.

## Known limitations

- A number like `1.320` (a dot followed by exactly three digits) is ambiguous. It is read as `1.32`. Write it as `1.320,00` or `1320` if it means one thousand three hundred and twenty.
- Only one value column and one grouping column are summarized per run.

## Ideas for next steps

- Config file (YAML) to save the options for recurring reports
- Several value columns and multi-level grouping
- Scheduled runs that email the report

## License

MIT
