"""Possible duplicates (AC18) and files imported before (AC19). Nothing is ever deleted
automatically: rows are flagged and the user decides."""

import sqlite3

from expenses import db


def duplicate_key(txn_date: str, amount_sen: int, merchant: str) -> tuple[str, int, str]:
    """Same date, same amount, same merchant after trimming and case-folding
    (requirements assumption 9)."""
    return txn_date, amount_sen, " ".join(merchant.casefold().split())


def flag_duplicates(conn: sqlite3.Connection, transactions: list[db.Transaction]) -> int:
    """Set is_duplicate_flag on each new transaction whose key matches a saved row or an
    earlier row in the same batch. Returns how many were flagged. Call before inserting."""
    seen = set()
    flagged = 0
    for t in transactions:
        key = duplicate_key(t.txn_date, t.amount_sen, t.merchant)
        saved = {duplicate_key(t.txn_date, t.amount_sen, m)
                 for m in db.merchants_on_date_with_amount(conn, t.txn_date, t.amount_sen)}
        if key in seen or key in saved:
            t.is_duplicate_flag = True
            flagged += 1
        seen.add(key)
    return flagged


def keep_duplicate(conn: sqlite3.Connection, txn_id: int) -> bool:
    """The user says a flagged row is genuine: clear the flag. False if not a flagged row."""
    return db.clear_duplicate_flag(conn, txn_id)


def remove_duplicate(conn: sqlite3.Connection, txn_id: int) -> bool:
    """The user removes a flagged row. False if the id is not a flagged row."""
    return db.delete_flagged_duplicate(conn, txn_id)


def remove_all_duplicates(conn: sqlite3.Connection, txn_ids: list[int]) -> int:
    """The user removes every flagged row in `txn_ids` (the ones on screen). Ids that are not
    flagged are skipped, so an ordinary transaction is never deleted. Returns how many went."""
    return sum(remove_duplicate(conn, txn_id) for txn_id in txn_ids)


def find_previous_import(conn: sqlite3.Connection, file_hash: str) -> sqlite3.Row | None:
    """The earlier import_log row for a file with the same content, so the screen can warn
    ("already imported as X on Y") and ask before importing again (AC19). None if new."""
    return db.find_import_by_hash(conn, file_hash)
