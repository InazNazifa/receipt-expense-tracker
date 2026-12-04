import csv

import pytest

from expenses import budgets, db, demo


@pytest.mark.parametrize("env, expected", [
    ({}, True),                                      # nothing set: safe default
    ({"EXPENSES_DB_PATH": "x.db"}, False),
    ({"EXPENSES_DB_PATH": "  "}, True),
    ({"DEMO_MODE": "1", "EXPENSES_DB_PATH": "x.db"}, True),
    ({"DEMO_MODE": "false"}, False),
    ({"DEMO_MODE": "On"}, True),
])
def test_demo_mode_rule(env, expected):  # AC32
    assert demo.demo_mode_on(env) is expected


def test_local_db_path():
    assert demo.local_db_path({}) == demo.DEFAULT_DB_PATH
    assert str(demo.local_db_path({"EXPENSES_DB_PATH": "a/b.db"})).replace("\\", "/") == "a/b.db"


def test_demo_database_has_the_sample_and_budgets():  # AC32
    conn, is_demo = demo.open_database({})
    assert is_demo
    with demo.DEMO_FILE.open(encoding="utf-8") as f:
        sample_rows = sum(1 for _ in csv.DictReader(f))
    assert len(db.fetch_transactions(conn)) == sample_rows
    log = db.fetch_import_log(conn)
    assert [r["file_name"] for r in log] == [demo.DEMO_LOG_NAME]  # not "transactions.csv"
    statuses = budgets.budget_status(conn, db.latest_month(conn))
    assert {s.category for s in statuses} == set(demo.DEMO_BUDGETS_SEN)
    assert any(s.warning for s in statuses)  # one budget is over, to show the message


def test_each_demo_session_is_separate():  # AC32: edits stay in the session
    first, _ = demo.open_database({"DEMO_MODE": "1"})
    db.delete_all(first)
    second, _ = demo.open_database({"DEMO_MODE": "1"})
    assert db.fetch_transactions(first) == []
    assert len(db.fetch_transactions(second)) > 1000


def test_local_mode_uses_a_file(tmp_path):
    path = tmp_path / "data.db"
    conn, is_demo = demo.open_database({"DEMO_MODE": "0", "EXPENSES_DB_PATH": str(path)})
    assert not is_demo and path.exists()
    assert db.fetch_transactions(conn) == []
    conn.close()
