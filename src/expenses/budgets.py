"""Monthly budgets per category (AC20, AC21). Limits are stored in integer sen."""

import re
import sqlite3
from dataclasses import dataclass

from expenses import db
from expenses.reports import format_rm
from expenses.validate import parse_amount

_MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def parse_limit_rm(text: str) -> int:
    """Turn what the user typed ('500', 'RM 1,250.50') into sen. Zero, negative and
    non-numeric input raise ValueError with a message for the screen (AC20)."""
    try:
        limit_sen = parse_amount(text)
    except ValueError:
        raise ValueError(
            "Please enter the limit as a number in RM, for example 500 or 1,250.50."
        ) from None
    if limit_sen <= 0:
        raise ValueError("The limit must be more than RM 0.00.")
    return limit_sen


def set_budget(conn: sqlite3.Connection, category: str, month: str, limit_sen: int) -> None:
    """Save the limit for a category and month ('YYYY-MM'), replacing any earlier one."""
    category_id = db.category_ids(conn).get(category)
    if category_id is None:
        raise ValueError(f"Unknown category {category!r}.")
    if not _MONTH.match(month):
        raise ValueError(f"Month must look like 2026-11, not {month!r}.")
    if limit_sen <= 0:
        raise ValueError("The limit must be more than RM 0.00.")
    with conn:
        db.save_budget(conn, category_id, month, limit_sen)


@dataclass
class BudgetStatus:
    category: str
    limit_sen: int
    spent_sen: int

    @property
    def remaining_sen(self) -> int:
        return max(self.limit_sen - self.spent_sen, 0)

    @property
    def percent_used(self) -> float:
        return self.spent_sen / self.limit_sen * 100

    @property
    def over_by_sen(self) -> int:
        """Above zero only when spent is strictly more than the limit (assumption 11)."""
        return max(self.spent_sen - self.limit_sen, 0)

    @property
    def text(self) -> str:
        """Spent, remaining and percent in words, shown beside the progress bar (AC20)."""
        return (f"Spent {format_rm(self.spent_sen)} of {format_rm(self.limit_sen)}, "
                f"{format_rm(self.remaining_sen)} left ({self.percent_used:.0f}% used)")

    @property
    def warning(self) -> str | None:
        """'Over budget by RM x.xx' when over the limit, else None (AC21)."""
        if self.over_by_sen == 0:
            return None
        return f"Over budget by {format_rm(self.over_by_sen)}"


def budget_status(conn: sqlite3.Connection, month: str) -> list[BudgetStatus]:
    """One status per budget set for the month. Spend comes from the `spend_by_category`
    report query (credits excluded), so the Budgets page and sql/reports.sql agree."""
    spent = {r["category"]: r["spend_sen"]
             for r in conn.execute(db.read_query("spend_by_category"), {"month": month})}
    return [BudgetStatus(r["category"], r["limit_sen"], spent.get(r["category"], 0))
            for r in db.fetch_budgets(conn, month)]
