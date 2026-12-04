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
    # Streamlit reruns a session's script on different threads, one run at a time, so the
    # connection kept in the session must be usable from any thread.
    conn = sqlite3.connect(path, check_same_thread=False)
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


def fetch_transactions_with_category(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Every transaction with its category name instead of the id, for the screens."""
    return conn.execute(
        """
        SELECT t.id, t.txn_date, t.merchant, t.description, t.amount_sen,
               COALESCE(c.name, 'Other') AS category, t.confidence, t.category_source,
               t.needs_review, t.source, t.is_duplicate_flag, t.file_hash, t.created_at
        FROM transactions AS t
        LEFT JOIN categories AS c ON c.id = t.category_id
        ORDER BY t.txn_date, t.id
        """
    ).fetchall()


def latest_month(conn: sqlite3.Connection) -> str | None:
    """'YYYY-MM' of the newest transaction, or None when there are none."""
    return conn.execute("SELECT substr(MAX(txn_date), 1, 7) FROM transactions").fetchone()[0]


def fetch_import_log(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM import_log ORDER BY id DESC").fetchall()


def rename_import(conn: sqlite3.Connection, log_id: int, file_name: str) -> None:
    """Change the name shown for one import in the log (used for the demo history)."""
    with conn:
        conn.execute("UPDATE import_log SET file_name = ? WHERE id = ?", (file_name, log_id))


def delete_all(conn: sqlite3.Connection) -> None:
    """Delete all of the user's data (AC30). The fixed category list and built-in (seed)
    rules are reference data, not user data, so they stay."""
    with conn:
        conn.execute("DELETE FROM transactions")
        conn.execute("DELETE FROM budgets")
        conn.execute("DELETE FROM import_log")
        conn.execute("DELETE FROM merchant_rules WHERE created_by = 'user'")


def save_budget(conn: sqlite3.Connection, category_id: int, month: str, limit_sen: int) -> None:
    """Set the limit for a category and month, replacing any earlier limit (AC20)."""
    conn.execute(
        """
        INSERT INTO budgets (category_id, month, limit_sen) VALUES (?, ?, ?)
        ON CONFLICT (category_id, month) DO UPDATE SET limit_sen = excluded.limit_sen
        """,
        (category_id, month, limit_sen),
    )


def fetch_budgets(conn: sqlite3.Connection, month: str) -> list[sqlite3.Row]:
    """Budgets for one month ('YYYY-MM') with the category name, in category order."""
    return conn.execute(
        """
        SELECT c.name AS category, b.limit_sen
        FROM budgets AS b JOIN categories AS c ON c.id = b.category_id
        WHERE b.month = ?
        ORDER BY c.id
        """,
        (month,),
    ).fetchall()


def category_ids(conn: sqlite3.Connection) -> dict[str, int]:
    """Category name -> id, for the fixed list (AC12)."""
    return {r["name"]: r["id"] for r in conn.execute("SELECT id, name FROM categories")}


def fetch_rules(conn: sqlite3.Connection, created_by: str) -> list[sqlite3.Row]:
    """Merchant rules made by 'seed' (built-in keywords) or 'user' (corrections)."""
    return conn.execute(
        "SELECT pattern, category_id FROM merchant_rules WHERE created_by = ?", (created_by,)
    ).fetchall()


def save_user_rule(conn: sqlite3.Connection, pattern: str, category_id: int) -> None:
    """Create the user's rule for a merchant, or change its category if it exists (AC17)."""
    conn.execute(
        """
        INSERT INTO merchant_rules (pattern, category_id, created_by) VALUES (?, ?, 'user')
        ON CONFLICT (pattern, created_by) DO UPDATE SET category_id = excluded.category_id
        """,
        (pattern, category_id),
    )


def fetch_transaction(conn: sqlite3.Connection, txn_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM transactions WHERE id = ?", (txn_id,)).fetchone()


def set_user_category(conn: sqlite3.Connection, txn_id: int, category_id: int) -> None:
    """A manual correction: the user's category, fully confident, no review needed (AC16)."""
    conn.execute(
        """
        UPDATE transactions
        SET category_id = ?, confidence = 1.0, category_source = 'user', needs_review = 0
        WHERE id = ?
        """,
        (category_id, txn_id),
    )


def merchants_on_date_with_amount(
    conn: sqlite3.Connection, txn_date: str, amount_sen: int
) -> list[str]:
    """Merchants of saved rows with this date and amount (the duplicate check, AC18)."""
    rows = conn.execute(
        "SELECT merchant FROM transactions WHERE txn_date = ? AND amount_sen = ?",
        (txn_date, amount_sen),
    )
    return [r["merchant"] for r in rows]


def clear_duplicate_flag(conn: sqlite3.Connection, txn_id: int) -> bool:
    """The user keeps a flagged row. Returns False if no flagged row has this id."""
    with conn:
        cursor = conn.execute(
            "UPDATE transactions SET is_duplicate_flag = 0 WHERE id = ? AND is_duplicate_flag = 1",
            (txn_id,),
        )
    return cursor.rowcount == 1


def delete_flagged_duplicate(conn: sqlite3.Connection, txn_id: int) -> bool:
    """The user removes a flagged row. Only flagged rows can be removed this way, so a
    wrong id can never delete an ordinary transaction. Returns False if nothing matched."""
    with conn:
        cursor = conn.execute(
            "DELETE FROM transactions WHERE id = ? AND is_duplicate_flag = 1", (txn_id,)
        )
    return cursor.rowcount == 1


def find_import_by_hash(conn: sqlite3.Connection, file_hash: str) -> sqlite3.Row | None:
    """The most recent import of a file with this content hash, or None (AC19)."""
    return conn.execute(
        "SELECT * FROM import_log WHERE file_hash = ? ORDER BY id DESC LIMIT 1", (file_hash,)
    ).fetchone()


def read_query(name: str) -> str:
    """Return the query called `name` from sql/reports.sql ("-- name: <name>" blocks)."""
    text = (SQL_DIR / "reports.sql").read_text(encoding="utf-8")
    # Split before each "-- name:" line; the first piece is the file's header comment.
    for block in re.split(r"^-- name: ", text, flags=re.MULTILINE)[1:]:
        block_name, _, sql = block.partition("\n")
        if block_name.strip() == name:
            return sql.strip()
    raise KeyError(f"No query named {name!r} in reports.sql")
