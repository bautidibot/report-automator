import pandas as pd
import pytest

from report_automator.summarizer import summarize


@pytest.fixture
def clean_sales():
    return pd.DataFrame(
        {
            "date": pd.to_datetime(["2026-01-05", "2026-01-20", "2026-02-03", "2026-02-10"]),
            "region": ["North", "South", "North", "North"],
            "amount": [100.0, 50.0, 30.0, 20.0],
        }
    )


def test_kpis(clean_sales):
    summary = summarize(clean_sales, "amount")
    assert summary.kpis["Records"] == 4
    assert summary.kpis["Total"] == 200.0
    assert summary.kpis["Average"] == 50.0
    assert summary.kpis["Maximum"] == 100.0
    assert summary.by_group is None and summary.by_month is None


def test_by_group_is_sorted_and_has_shares(clean_sales):
    by_group = summarize(clean_sales, "amount", group_by="region").by_group
    assert by_group["region"].tolist() == ["North", "South"]
    assert by_group["total"].tolist() == [150.0, 50.0]
    assert by_group["records"].tolist() == [3, 1]
    assert by_group["share"].sum() == pytest.approx(1.0)


def test_by_month_totals_and_change(clean_sales):
    by_month = summarize(clean_sales, "amount", date_column="date").by_month
    assert by_month["month"].tolist() == ["2026-01", "2026-02"]
    assert by_month["total"].tolist() == [150.0, 50.0]
    assert by_month["change_vs_prev"].iloc[1] == pytest.approx(-2 / 3)


def test_change_from_zero_month_is_blank_not_infinite():
    df = pd.DataFrame({"date": pd.to_datetime(["2026-01-05", "2026-02-05"]), "amount": [0.0, 10.0]})
    by_month = summarize(df, "amount", date_column="date").by_month
    assert pd.isna(by_month["change_vs_prev"].iloc[1])


def test_unknown_group_column_raises_helpful_error(clean_sales):
    with pytest.raises(KeyError, match="Available columns"):
        summarize(clean_sales, "amount", group_by="country")
