import time
from pathlib import Path

import pytest

from expenses import db
from expenses.categorise import (
    choose_category,
    correct_category,
    load_rules,
    matches,
    rule_pattern_for,
)
from expenses.importers import import_csv
from expenses.model import load_model

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample"
FOOD, GROCERIES, TRANSPORT, OTHER = 1, 2, 3, 10


@pytest.fixture
def conn():
    connection = db.connect(":memory:")
    yield connection
    connection.close()


def csv_bytes(*lines: str) -> bytes:
    return ("Date,Description,Amount\n" + "\n".join(lines) + "\n").encode()


def category_of(conn, merchant: str) -> tuple:
    row = conn.execute(
        "SELECT category_id, confidence, category_source, needs_review FROM transactions "
        "WHERE merchant = ? ORDER BY id DESC", (merchant,)).fetchone()
    return tuple(row)


def test_whole_word_matching():
    assert matches("rest", "rest selera kampung")
    assert matches("stesen minyak", "pos purchase stesen minyak laju")
    assert not matches("rest", "interest charge")
    assert not matches("pasar", "pasaraya rakyat")


def test_keyword_rule_gives_category_with_confidence_0_9(conn):
    _, keywords = load_rules(conn)
    result = choose_category("POS PURCHASE Restoran Selera Kampung KL", [], keywords)
    assert (result.category_id, result.confidence, result.source, result.needs_review) == (
        FOOD, 0.9, "rule", False)


def test_longer_keyword_wins_over_shorter(conn):
    conn.execute("INSERT INTO merchant_rules (pattern, category_id, created_by) "
                 "VALUES ('laju', 2, 'seed')")
    _, keywords = load_rules(conn)
    assert choose_category("STESEN MINYAK LAJU", [], keywords).category_id == TRANSPORT


def test_unknown_merchant_is_other_and_flagged_for_review(conn):  # AC13
    _, keywords = load_rules(conn)
    result = choose_category("ZQX HOLDINGS", [], keywords)
    assert (result.category_id, result.confidence, result.source, result.needs_review) == (
        OTHER, 0.0, "rule", True)


def test_user_rule_beats_keyword_rule(conn):  # AC13
    _, keywords = load_rules(conn)
    result = choose_category("RESTORAN ABC", [("restoran abc", GROCERIES)], keywords)
    assert (result.category_id, result.confidence, result.source) == (GROCERIES, 1.0, "user")


def test_model_slot_runs_only_when_no_rule_matches(conn):
    _, keywords = load_rules(conn)
    calls = []

    def model(text):
        calls.append(text)
        return (GROCERIES, 0.7)

    assert choose_category("RESTORAN ABC", [], keywords, model).source == "rule"
    result = choose_category("ZQX HOLDINGS", [], keywords, model)
    assert (result.category_id, result.confidence, result.source) == (GROCERIES, 0.7, "model")
    assert calls == ["zqx holdings"]


def test_every_imported_row_has_a_category(conn):  # AC12
    import_csv(conn, "a.csv", (SAMPLE / "statement_bank_a_2026_11.csv").read_bytes())
    rows = db.fetch_transactions(conn)
    assert len(rows) == 177
    assert all(r["category_id"] in range(1, 11) for r in rows)
    assert all(0 <= r["confidence"] <= 1 for r in rows)
    assert {r["category_source"] for r in rows} <= {"rule", "model", "user"}
    unknown = [r for r in rows if r["needs_review"]]
    assert all(r["category_id"] == OTHER for r in unknown)


def test_sample_month_imported_and_categorised_in_under_60_seconds(conn):  # AC7
    data = (SAMPLE / "statement_bank_a_2026_11.csv").read_bytes()
    load_model()  # loaded once, as the app does at start; the import below uses it
    start = time.perf_counter()
    result = import_csv(conn, "statement_bank_a_2026_11.csv", data)  # app default: rules + model
    seconds = time.perf_counter() - start
    assert any(t.category_source == "model" for t in result.transactions)  # model really ran
    print(f"AC7: {result.rows_ok} rows imported and categorised in {seconds:.3f} s")
    assert result.rows_ok >= 150
    assert seconds < 60


def test_rule_pattern_drops_reference_number():
    assert rule_pattern_for("  KEDAI  Pak Abu REF123456 ") == "kedai pak abu"
    assert rule_pattern_for("Kedai Pak Abu") == "kedai pak abu"


def test_correction_sets_user_category_and_persists(conn):  # AC16
    import_csv(conn, "a.csv", csv_bytes("01/11/2026,ZQX HOLDINGS,-10.00"))
    txn_id = db.fetch_transactions(conn)[0]["id"]
    correct_category(conn, txn_id, "Shopping")
    # A new connection would see it too: the change is committed.
    assert not conn.in_transaction
    assert category_of(conn, "ZQX HOLDINGS") == (7, 1.0, "user", 0)
    rules = conn.execute("SELECT pattern, category_id, created_by FROM merchant_rules "
                         "WHERE created_by = 'user'").fetchall()
    assert [tuple(r) for r in rules] == [("zqx holdings", 7, "user")]


def test_correction_is_used_for_the_next_import(conn):  # AC17
    import_csv(conn, "first.csv", csv_bytes("01/11/2026,RESTORAN ABC,-10.00"))
    assert category_of(conn, "RESTORAN ABC")[0] == FOOD  # keyword rule
    correct_category(conn, db.fetch_transactions(conn)[0]["id"], "Groceries")

    import_csv(conn, "second.csv", csv_bytes("05/12/2026,Restoran ABC REF998877,-12.00",
                                             "06/12/2026,POS PURCHASE RESTORAN ABC,-8.00"))
    for merchant in ["Restoran ABC REF998877", "POS PURCHASE RESTORAN ABC"]:
        assert category_of(conn, merchant) == (GROCERIES, 1.0, "user", 0)


def test_correcting_again_updates_the_rule(conn):
    import_csv(conn, "a.csv", csv_bytes("01/11/2026,ZQX HOLDINGS,-10.00"))
    txn_id = db.fetch_transactions(conn)[0]["id"]
    correct_category(conn, txn_id, "Shopping")
    correct_category(conn, txn_id, "Health")
    rules = db.fetch_rules(conn, "user")
    assert [(r["pattern"], r["category_id"]) for r in rules] == [("zqx holdings", 6)]


@pytest.mark.parametrize("txn_id, category", [(1, "Snacks"), (1, ""), (999, "Food")])
def test_bad_correction_gives_message_and_changes_nothing(conn, txn_id, category):
    import_csv(conn, "a.csv", csv_bytes("01/11/2026,ZQX HOLDINGS,-10.00"))
    with pytest.raises(ValueError):
        correct_category(conn, txn_id, category)
    assert category_of(conn, "ZQX HOLDINGS") == (OTHER, 0.0, "rule", 1)
    assert db.fetch_rules(conn, "user") == []


def test_seed_rules_never_use_a_holdout_merchant_name(conn):  # AC14 fairness check
    import csv
    with (SAMPLE / "categorisation_labelled.csv").open(encoding="utf-8") as f:
        holdout = {r["merchant"].casefold() for r in csv.DictReader(f) if r["split"] == "holdout"}
    patterns = {r["pattern"] for r in db.fetch_rules(conn, "seed")}
    assert not patterns & holdout
