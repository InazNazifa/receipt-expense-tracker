"""Tables and figures for the Transactions and Dashboard pages.

The screens load every row once with `load_transactions`, then pass it through
`filter_transactions`. The table, the dashboard figures and the export all use that one
filtered DataFrame, so they always agree (AC29). Money stays in integer sen; spend is shown
as a positive number and credits (salary, refunds) are left out of spend (assumption 7).
"""

import sqlite3
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import pandas as pd

from expenses import db
from expenses.forecast import Forecast
from expenses.unusual import flag_unusual

COLUMNS = ["id", "txn_date", "merchant", "description", "amount_sen", "category",
           "confidence", "category_source", "needs_review", "source", "is_duplicate_flag",
           "file_hash", "created_at"]


def format_rm(sen: int) -> str:
    """'RM 1,234.50' or '-RM 12.50'. Decimal keeps the sen exact."""
    rm = Decimal(abs(int(sen))).scaleb(-2)
    return f"{'-' if sen < 0 else ''}RM {rm:,.2f}"


def load_transactions(conn: sqlite3.Connection) -> pd.DataFrame:
    """All transactions with the category name and the unusual-spend flag (AC24).
    Unusual is judged on the full history before any filter, so a filter never changes it."""
    rows = [dict(r) for r in db.fetch_transactions_with_category(conn)]
    df = pd.DataFrame(rows, columns=COLUMNS)
    df["amount_sen"] = df["amount_sen"].astype("int64")
    return flag_unusual(df)


def filter_transactions(
    df: pd.DataFrame,
    start: date | None = None,
    end: date | None = None,
    categories: list[str] | None = None,
) -> pd.DataFrame:
    """Rows dated start..end (both included) in any of `categories`.
    None (or an empty category list) means no limit on that side."""
    keep = pd.Series(True, index=df.index)
    if start is not None:
        keep &= df["txn_date"] >= start.isoformat()  # ISO dates sort as text
    if end is not None:
        keep &= df["txn_date"] <= end.isoformat()
    if categories:
        keep &= df["category"].isin(categories)
    return df[keep]


def spending(df: pd.DataFrame) -> pd.DataFrame:
    """Only money going out, with `spend_sen` as a positive amount and `month` as 'YYYY-MM'."""
    out = df[df["amount_sen"] < 0].copy()
    out["spend_sen"] = -out["amount_sen"]
    out["month"] = out["txn_date"].str[:7]
    return out


@dataclass
class Summary:
    total_spend_sen: int
    latest_month: str | None
    latest_spend_sen: int
    previous_month: str | None
    previous_spend_sen: int | None  # None when the previous month is not in the data shown
    change_sen: int | None
    change_pct: float | None  # None when there is no previous month or it had no spend
    top_category: str | None
    top_category_spend_sen: int


def previous_month(month: str) -> str:
    """'2026-01' -> '2025-12'."""
    year, mon = int(month[:4]), int(month[5:7])
    return f"{year - 1}-12" if mon == 1 else f"{year}-{mon - 1:02d}"


def summarise(df: pd.DataFrame) -> Summary:
    """Headline figures for the rows shown (AC27). The change compares the latest month in
    those rows with the calendar month before it, also taken from those rows."""
    spend = spending(df)
    total = int(spend["spend_sen"].sum())
    if spend.empty:
        return Summary(total, None, 0, None, None, None, None, None, 0)
    by_month = spend.groupby("month")["spend_sen"].sum()
    latest = by_month.index.max()
    before = previous_month(latest)
    latest_spend = int(by_month[latest])
    previous_spend = int(by_month[before]) if before in by_month.index else None
    change = latest_spend - previous_spend if previous_spend is not None else None
    pct = change / previous_spend * 100 if previous_spend else None
    # "Other" is not a category anyone can act on, so the top category skips it;
    # it falls back to Other only when nothing else has spend.
    by_category = spend.groupby("category")["spend_sen"].sum()
    named = by_category.drop("Other", errors="ignore")
    if not named.empty:
        by_category = named
    return Summary(total, latest, latest_spend, before, previous_spend, change, pct,
                   by_category.idxmax(), int(by_category.max()))


def _with_labels(table: pd.DataFrame) -> pd.DataFrame:
    """Add RM columns: `spend_rm` for chart axes, `label` for the text on each bar (AC28)."""
    table["spend_rm"] = table["spend_sen"] / 100
    table["label"] = table["spend_sen"].map(format_rm)
    return table


def monthly_trend(df: pd.DataFrame) -> pd.DataFrame:
    """Spend per month, oldest first: month, spend_sen, spend_rm, label."""
    spend = spending(df)
    table = spend.groupby("month", as_index=False)["spend_sen"].sum().sort_values("month")
    return _with_labels(table)


def category_breakdown(df: pd.DataFrame) -> pd.DataFrame:
    """Spend per category, largest first, with its share of the total in percent."""
    spend = spending(df)
    table = spend.groupby("category", as_index=False)["spend_sen"].sum()
    table = table.sort_values("spend_sen", ascending=False, ignore_index=True)
    table["share_pct"] = (table["spend_sen"] / table["spend_sen"].sum() * 100).round(1)
    return _with_labels(table)


def top_merchants(df: pd.DataFrame, n: int = 5) -> pd.DataFrame:
    """The n merchants with the most spend: merchant, spend_sen, transactions."""
    spend = spending(df)
    table = spend.groupby("merchant", as_index=False).agg(
        spend_sen=("spend_sen", "sum"), transactions=("spend_sen", "size"))
    table = table.sort_values(["spend_sen", "merchant"], ascending=[False, True])
    return _with_labels(table.head(n).reset_index(drop=True))


def flags_text(row: pd.Series) -> str:
    """Markers in words, so they do not rely on colour (AC18, AC13, AC24)."""
    flags = []
    if row["is_duplicate_flag"]:
        flags.append("possible duplicate")
    if row["needs_review"]:
        flags.append("needs review")
    if row["unusual"]:
        flags.append(f"unusual: {row['unusual_reason']}")
    return "; ".join(flags)


def transactions_table(df: pd.DataFrame) -> pd.DataFrame:
    """The columns shown on the Transactions page."""
    return pd.DataFrame({
        "id": df["id"],
        "date": df["txn_date"],
        "merchant": df["merchant"],
        "amount": df["amount_sen"].map(format_rm),
        "category": df["category"],
        "set by": df["category_source"],
        "confidence": df["confidence"],
        "flags": df.apply(flags_text, axis=1) if not df.empty else pd.Series(dtype=str),
    }).reset_index(drop=True)


def changed_categories(before: pd.DataFrame, after: pd.DataFrame) -> list[tuple[int, str]]:
    """(id, new category) for each row whose category was edited in the table."""
    changed = before["category"] != after["category"]
    rows = after[changed]
    return [(int(i), str(c)) for i, c in zip(rows["id"], rows["category"])]


def forecast_text(result: Forecast) -> str:
    """The forecast in one sentence (AC22): no number unless there are 3+ full months."""
    if result.point_sen is None:
        return result.message
    # Say what the range is: it is not a probability interval.
    if result.method == "ses":
        range_kind = "range = forecast plus or minus its average past error"
    else:
        range_kind = "range = lowest to highest of the last 3 months"
    return (f"Next month: about {format_rm(result.point_sen)} ({range_kind}: "
            f"{format_rm(result.low_sen)} to {format_rm(result.high_sen)}), from "
            f"{result.months_used} full months. {result.message}")
