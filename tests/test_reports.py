import io
from datetime import date

import pandas as pd
import pytest

from expenses import db, export, reports
from expenses.categorise import categorise_transaction
from expenses.forecast import Forecast
from expenses.importers import import_csv

ROWS = [
    "15/09/2026,Restoran Selera,-10.00",
    "03/10/2026,Restoran Selera,-20.00",
    "04/10/2026,Petronas Stesen Minyak,-50.00",
    "05/10/2026,Gaji Syarikat,3000.00",  # credit: never spend
    "01/11/2026,Restoran Selera,-30.50",
    "02/11/2026,Petronas Stesen Minyak,-40.00",
    "02/11/2026,Kedai Misteri,-5.25",
    "02/11/2026,Kedai Misteri,-5.25",  # same date, amount, merchant: flagged duplicate
]


@pytest.fixture
def conn():
    connection = db.connect(":memory:")
    data = ("Date,Description,Amount\n" + "\n".join(ROWS) + "\n").encode()
    # Rules only, so "Kedai Misteri" stays in Other whatever the model guesses.
    import_csv(connection, "small.csv", data, categorise=categorise_transaction)
    yield connection
    connection.close()


@pytest.fixture
def df(conn):
    return reports.load_transactions(conn)


def test_format_rm():
    assert reports.format_rm(123450) == "RM 1,234.50"
    assert reports.format_rm(-1250) == "-RM 12.50"
    assert reports.format_rm(5) == "RM 0.05"


def test_load_transactions_has_names_and_flags(df):
    assert len(df) == len(ROWS)
    assert set(df["category"]) <= {"Food", "Transport", "Other"}
    assert df["is_duplicate_flag"].sum() == 1
    assert {"unusual", "unusual_reason"} <= set(df.columns)


def test_filter_by_date_and_category(df):
    nov = reports.filter_transactions(df, date(2026, 11, 1), date(2026, 11, 30))
    assert len(nov) == 4
    food = reports.filter_transactions(df, categories=["Food"])
    assert set(food["merchant"]) == {"Restoran Selera"}
    assert reports.filter_transactions(df, categories=[]).equals(df)  # empty list = all


def test_filter_includes_both_end_dates(df):
    one_day = reports.filter_transactions(df, date(2026, 10, 3), date(2026, 10, 3))
    assert list(one_day["txn_date"]) == ["2026-10-03"]


def test_empty_filter_result_is_empty_not_an_error(df):  # AC29
    none = reports.filter_transactions(df, date(2030, 1, 1), date(2030, 1, 31))
    assert none.empty
    assert reports.summarise(none).total_spend_sen == 0
    assert reports.transactions_table(none).empty
    assert reports.monthly_trend(none).empty


def test_table_dashboard_and_export_agree(df):  # AC29
    shown = reports.filter_transactions(df, date(2026, 10, 1), date(2026, 11, 30), ["Food"])
    table = reports.transactions_table(shown)
    exported = pd.read_csv(io.BytesIO(export.to_csv_bytes(shown)), encoding="utf-8-sig")
    summary = reports.summarise(shown)
    assert list(table["id"]) == list(exported["id"]) == list(shown["id"])
    spend_in_export = -exported.loc[exported["amount_sen"] < 0, "amount_sen"].sum()
    assert summary.total_spend_sen == spend_in_export == 2000 + 3050


def test_summary_matches_an_independent_sum(df):  # AC27
    # Worked out by hand from ROWS: spending only, credit left out.
    s = reports.summarise(df)
    assert s.total_spend_sen == 1000 + 2000 + 5000 + 3050 + 4000 + 525 + 525
    assert (s.latest_month, s.previous_month) == ("2026-11", "2026-10")
    assert s.latest_spend_sen == 3050 + 4000 + 525 + 525
    assert s.previous_spend_sen == 7000
    assert s.change_sen == 8100 - 7000
    assert s.change_pct == pytest.approx(1100 / 7000 * 100)
    assert s.top_category == "Transport" and s.top_category_spend_sen == 9000


def test_no_previous_month_gives_no_change(df):
    s = reports.summarise(reports.filter_transactions(df, date(2026, 11, 1)))
    assert s.previous_spend_sen is None and s.change_sen is None and s.change_pct is None


def test_previous_month_across_new_year():
    assert reports.previous_month("2026-01") == "2025-12"
    assert reports.previous_month("2026-11") == "2026-10"


def test_charts_tables(df):  # AC28
    trend = reports.monthly_trend(df)
    assert list(trend["month"]) == ["2026-09", "2026-10", "2026-11"]
    assert list(trend["spend_sen"]) == [1000, 7000, 8100]
    assert list(trend["label"]) == ["RM 10.00", "RM 70.00", "RM 81.00"]
    breakdown = reports.category_breakdown(df)
    assert breakdown["spend_sen"].sum() == reports.summarise(df).total_spend_sen
    assert breakdown["share_pct"].sum() == pytest.approx(100, abs=0.2)
    top = reports.top_merchants(df, n=2)
    assert list(top["merchant"]) == ["Petronas Stesen Minyak", "Restoran Selera"]
    assert list(top["transactions"]) == [2, 3]


def test_flags_are_words(df):  # AC18, AC13
    table = reports.transactions_table(df)
    flags = table.set_index("merchant")["flags"]
    assert "possible duplicate" in " ".join(flags.loc["Kedai Misteri"])
    assert "needs review" in flags.loc["Kedai Misteri"].iloc[0]


def test_changed_categories(df):
    before = reports.transactions_table(df)
    after = before.copy()
    after.loc[0, "category"] = "Health"
    assert reports.changed_categories(before, after) == [(int(before.loc[0, "id"]), "Health")]
    assert reports.changed_categories(before, before.copy()) == []


def test_forecast_text():  # AC22
    assert "Not enough data" in reports.forecast_text(Forecast(message="Not enough data: x"))
    text = reports.forecast_text(Forecast(message="Baseline.", method="baseline", point_sen=10000,
                                          low_sen=9000, high_sen=11000, months_used=3))
    assert "RM 100.00" in text and "RM 90.00 to RM 110.00" in text
    assert "lowest to highest of the last 3 months" in text  # not a probability interval
    ses = reports.forecast_text(Forecast(message="SES.", method="ses", point_sen=10000,
                                         low_sen=9500, high_sen=10500, months_used=24))
    assert "plus or minus its average past error" in ses


def test_top_category_skips_other():
    df = pd.DataFrame({"txn_date": ["2026-11-01", "2026-11-02"], "amount_sen": [-9000, -100],
                       "category": ["Other", "Food"]})
    assert reports.summarise(df).top_category == "Food"
