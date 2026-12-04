"""Demo mode or local mode (AC32): which database the app opens and what goes in it.

- Demo mode: a new in-memory SQLite database for each browser session, loaded with the
  sample history and a few budgets. Visitor edits live only in that session; a new
  session (or a restart) starts again from the sample. Nothing is written to disk.
- Local mode: a SQLite file that keeps the data between runs.

Rule: DEMO_MODE=1/true/yes/on forces demo mode and DEMO_MODE=0/false/no/off forces local
mode. If DEMO_MODE is not set, demo mode is on unless EXPENSES_DB_PATH is set. So a
hosted copy with no settings is safe by default: it never stores a visitor's data on disk.
"""

import sqlite3
from collections.abc import Mapping
from pathlib import Path

from expenses import budgets, db
from expenses.importers import import_csv

ROOT = Path(__file__).resolve().parents[2]
SAMPLE_DIR = ROOT / "data" / "sample"
DEMO_FILE = SAMPLE_DIR / "transactions.csv"
DEFAULT_DB_PATH = ROOT / "data" / "private" / "expenses.db"
# Name shown in the import log for the history loaded at start, so a visitor does not
# think they imported it.
DEMO_LOG_NAME = "Demo sample history (loaded at start)"
# Limits in sen for the latest month of the sample. Food is set below the sample's spend so
# the "Over budget" message can be seen straight away.
DEMO_BUDGETS_SEN = {"Food": 100_000, "Groceries": 120_000, "Transport": 80_000,
                    "Utilities": 50_000}
_ON = {"1", "true", "yes", "on"}
_OFF = {"0", "false", "no", "off"}


def demo_mode_on(env: Mapping[str, str]) -> bool:
    flag = env.get("DEMO_MODE", "").strip().lower()
    if flag in _ON:
        return True
    if flag in _OFF:
        return False
    return not env.get("EXPENSES_DB_PATH", "").strip()


def local_db_path(env: Mapping[str, str]) -> Path:
    return Path(env.get("EXPENSES_DB_PATH", "").strip() or DEFAULT_DB_PATH)


def load_demo_data(conn: sqlite3.Connection) -> None:
    """Import the sample history through the normal importer and categoriser, so the demo
    shows what the app really does (including rows left as Other for review), then set
    the demo budgets for the latest month in it."""
    result = import_csv(conn, DEMO_FILE.name, DEMO_FILE.read_bytes())
    db.rename_import(conn, result.log_id, DEMO_LOG_NAME)
    latest_month = db.latest_month(conn)
    for category, limit_sen in DEMO_BUDGETS_SEN.items():
        budgets.set_budget(conn, category, latest_month, limit_sen)


def open_database(env: Mapping[str, str]) -> tuple[sqlite3.Connection, bool]:
    """(connection, demo mode?) for one app session."""
    if demo_mode_on(env):
        conn = db.connect(":memory:")
        load_demo_data(conn)
        return conn, True
    return db.connect(local_db_path(env)), False
