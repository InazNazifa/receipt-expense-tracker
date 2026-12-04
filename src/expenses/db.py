"""All database access. Every value goes in through ? or :name placeholders, never by
building SQL text from user input, so a merchant name can never change a query."""

import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

SQL_DIR = Path(__file__).resolve().parents[2] / "sql"


@dataclass
class Transaction:
    """One money movement, ready to be saved. Amounts are integer sen; spending is negative."""

    txn_date: str  # ISO date YYYY-MM-DD
    merchant: str
    description: str
    amount_sen: int
    source: str = "csv"
    file_hash: str | None = None
    # Filled in by categorisation (issue #2); left empty until then.
    category_id: int | None = None
    confidence: float | None = None
    category_source: str | None = None
    needs_review: bool = False
    is_duplicate_flag: bool = False


def connect(path: str | Path) -> sqlite3.Connection:
    """Open (or create) the database and make sure all tables exist. Use ':memory:' in tests."""
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row  # rows can be read by column name
    conn.execute("PRAGMA foreign_keys = ON")
    init_schema(conn)
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    """Run sql/schema.sql. It is a fixed file in the repo, with no user input in it."""
    conn.executescript((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))


def insert_transactions(conn: sqlite3.Connection, transactions: list[Transaction]) -> None:
    conn.executemany(
        """
        INSERT INTO transactions (txn_date, merchant, description, amount_sen, category_id,
            confidence, category_source, needs_review, source, file_hash, is_duplicate_flag)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                t.txn_date, t.merchant, t.description, t.amount_sen, t.category_id,
                t.confidence, t.category_source, int(t.needs_review), t.source, t.file_hash,
                int(t.is_duplicate_flag),
            )
            for t in transactions
        ],
    )


def insert_import_log(
    conn: sqlite3.Connection,
    file_name: str,
    file_hash: str,
    rows_ok: int,
    rows_rejected: int,
    reason_summary: str,
) -> int:
    """Write one audit row for an import and return its id (AC5)."""
    cursor = conn.execute(
        """
        INSERT INTO import_log (file_name, file_hash, rows_ok, rows_rejected, reason_summary)
        VALUES (?, ?, ?, ?, ?)
        """,
        (file_name, file_hash, rows_ok, rows_rejected, reason_summary),
    )
    return cursor.lastrowid


def fetch_transactions(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM transactions ORDER BY txn_date, id").fetchall()


def fetch_import_log(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM import_log ORDER BY id DESC").fetchall()


def delete_all(conn: sqlite3.Connection) -> None:
    """Delete all of the user's data (AC30). The fixed category list and built-in (seed)
    rules are reference data, not user data, so they stay."""
    with conn:
        conn.execute("DELETE FROM transactions")
        conn.execute("DELETE FROM budgets")
        conn.execute("DELETE FROM import_log")
        conn.execute("DELETE FROM merchant_rules WHERE created_by = 'user'")


def read_query(name: str) -> str:
    """Return the query called `name` from sql/reports.sql ("-- name: <name>" blocks)."""
    text = (SQL_DIR / "reports.sql").read_text(encoding="utf-8")
    # Split before each "-- name:" line; the first piece is the file's header comment.
    for block in re.split(r"^-- name: ", text, flags=re.MULTILINE)[1:]:
        block_name, _, sql = block.partition("\n")
        if block_name.strip() == name:
            return sql.strip()
    raise KeyError(f"No query named {name!r} in reports.sql")
