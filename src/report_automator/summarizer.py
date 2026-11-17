"""Build summary tables from clean data."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .cleaner import normalize_column_name


@dataclass
class Summary:
    kpis: dict[str, float]
    by_group: pd.DataFrame | None
    by_month: pd.DataFrame | None


def summarize(
    df: pd.DataFrame,
    value_column: str,
    group_by: str | None = None,
    date_column: str | None = None,
) -> Summary:
    """Compute overall KPIs, totals per group and totals per month."""
    value_column = normalize_column_name(value_column)
    values = df[value_column]

    kpis = {
        "Records": int(values.count()),
        "Total": float(values.sum()),
        "Average": float(values.mean()) if len(values) else 0.0,
        "Minimum": float(values.min()) if len(values) else 0.0,
        "Maximum": float(values.max()) if len(values) else 0.0,
    }

    by_group = None
    if group_by:
        group_by = normalize_column_name(group_by)
        by_group = (
            df.assign(**{group_by: df[group_by].fillna("(blank)")})
            .groupby(group_by)[value_column]
            .agg(total="sum", average="mean", records="count")
            .sort_values("total", ascending=False)
            .reset_index()
        )
        grand_total = by_group["total"].sum()
        by_group["share"] = by_group["total"] / grand_total if grand_total else 0.0

    by_month = None
    if date_column:
        date_column = normalize_column_name(date_column)
        by_month = (
            df.groupby(df[date_column].dt.to_period("M"))[value_column]
            .agg(total="sum", records="count")
            .reset_index()
            .rename(columns={date_column: "month"})
        )
        by_month["month"] = by_month["month"].astype(str)
        by_month["change_vs_prev"] = by_month["total"].pct_change()

    return Summary(kpis=kpis, by_group=by_group, by_month=by_month)
