import sqlite3

import pytest

from expenses import db


@pytest.fixture
def conn():
    connection = db.connect(":memory:")
    yield connection
    connection.close()


def txn(**changes) -> db.Transaction:
    values = {"txn_date": "2026-11-01", "merchant": "KOPITIAM", "description": "KOPITIAM",
              "amount_sen": -1250}
    values.update(changes)
    return db.Transaction(**values)


def test_schema_seeds_the_ten_categories(conn):
    names = [r["name"] for r in conn.execute("SELECT name FROM categories ORDER BY id")]
    assert names == ["Food", "Groceries", "Transport", "Utilities", "Housing", "Health",
                     "Shopping", "Entertainment", "Education", "Other"]


def test_schema_can_run_twice(conn):
    db.init_schema(conn)
    assert conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0] == 10


def test_all_tables_exist(conn):
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"transactions", "categories", "merchant_rules", "budgets", "import_log"} <= tables


def test_connect_creates_a_file_database(tmp_path):
    path = tmp_path / "sub" / "expenses.db"
    db.connect(path).close()
    assert path.exists()


def test_insert_and_fetch_transaction(conn):
    db.insert_transactions(conn, [txn()])
    row = db.fetch_transactions(conn)[0]
    assert (row["amount_sen"], row["source"], row["is_duplicate_flag"]) == (-1250, "csv", 0)
    assert row["category_id"] is None  # categorisation is issue #2


def test_merchant_text_is_stored_as_data_not_sql(conn):
    nasty = "X'); DROP TABLE transactions; --"
    db.insert_transactions(conn, [txn(merchant=nasty, description=nasty)])
    assert db.fetch_transactions(conn)[0]["merchant"] == nasty


def test_bad_source_value_is_refused_by_the_database(conn):
    with pytest.raises(sqlite3.IntegrityError):
        db.insert_transactions(conn, [txn(source="email")])


def test_delete_all_empties_user_tables_and_keeps_reference_data(conn):
    db.insert_transactions(conn, [txn()])
    db.insert_import_log(conn, "a.csv", "abc", 1, 0, "none")
    conn.execute("INSERT INTO budgets (category_id, month, limit_sen) VALUES (1, '2026-11', 50000)")
    conn.execute("INSERT INTO merchant_rules (pattern, category_id, created_by) "
                 "VALUES ('kopitiam', 1, 'user'), ('restoran', 1, 'seed')")
    db.delete_all(conn)
    for table in ["transactions", "import_log", "budgets"]:
        assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0
    rules = conn.execute("SELECT created_by FROM merchant_rules").fetchall()
    assert [r[0] for r in rules] == ["seed"]
    assert conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0] == 10


def test_report_queries_run(conn):
    db.insert_transactions(conn, [
        txn(amount_sen=-1000), txn(amount_sen=-500, category_id=2),
        txn(amount_sen=580000),  # salary: not spend
        txn(txn_date="2026-10-15", amount_sen=-200),
    ])
    monthly = conn.execute(db.read_query("monthly_spend")).fetchall()
    assert [(r["month"], r["spend_sen"]) for r in monthly] == [("2026-10", 200),
                                                              ("2026-11", 1500)]
    by_cat = conn.execute(db.read_query("spend_by_category"), {"month": "2026-11"}).fetchall()
    assert [(r["category"], r["spend_sen"]) for r in by_cat] == [("Other", 1000),
                                                                ("Groceries", 500)]


def test_unknown_query_name():
    with pytest.raises(KeyError):
        db.read_query("nope")
