from pathlib import Path

import pytest

from expenses import db
from expenses.duplicates import (
    find_previous_import,
    keep_duplicate,
    remove_all_duplicates,
    remove_duplicate,
)
from expenses.importers import file_hash, import_csv

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample"


@pytest.fixture
def conn():
    connection = db.connect(":memory:")
    yield connection
    connection.close()


def csv_bytes(*lines: str) -> bytes:
    return ("Date,Description,Amount\n" + "\n".join(lines) + "\n").encode()


def flags(conn) -> list[tuple]:
    return [(r["txn_date"], r["merchant"], r["is_duplicate_flag"])
            for r in db.fetch_transactions(conn)]


def test_same_date_amount_merchant_in_a_later_file_is_flagged(conn):  # AC18
    import_csv(conn, "a.csv", csv_bytes("01/11/2026,Kedai Pak Abu,-10.00"))
    import_csv(conn, "b.csv", csv_bytes("01/11/2026,  KEDAI PAK ABU ,-10.00"))
    assert [f[2] for f in flags(conn)] == [0, 1]
    assert len(db.fetch_transactions(conn)) == 2  # flagged, not deleted


def test_repeat_within_one_file_is_flagged(conn):  # AC18
    import_csv(conn, "a.csv", csv_bytes("01/11/2026,Kedai Pak Abu,-10.00",
                                        "01/11/2026,kedai pak abu,-10.00"))
    assert [f[2] for f in flags(conn)] == [0, 1]


@pytest.mark.parametrize("second_row", [
    "02/11/2026,Kedai Pak Abu,-10.00",   # different day
    "01/11/2026,Kedai Pak Abu,-10.01",   # different amount
    "01/11/2026,Kedai Pak Ali,-10.00",   # different merchant
])
def test_near_misses_are_not_flagged(conn, second_row):  # AC18
    import_csv(conn, "a.csv", csv_bytes("01/11/2026,Kedai Pak Abu,-10.00", second_row))
    assert [f[2] for f in flags(conn)] == [0, 0]


def test_user_keeps_a_flagged_row(conn):  # AC18
    import_csv(conn, "a.csv", csv_bytes("01/11/2026,X,-10.00", "01/11/2026,X,-10.00"))
    flagged_id = db.fetch_transactions(conn)[1]["id"]
    assert keep_duplicate(conn, flagged_id)
    assert [f[2] for f in flags(conn)] == [0, 0]
    assert not keep_duplicate(conn, flagged_id)  # no longer flagged


def test_user_removes_a_flagged_row_only(conn):  # AC18
    import_csv(conn, "a.csv", csv_bytes("01/11/2026,X,-10.00", "01/11/2026,X,-10.00"))
    original_id, flagged_id = (r["id"] for r in db.fetch_transactions(conn))
    assert not remove_duplicate(conn, original_id)  # unflagged rows cannot be removed here
    assert remove_duplicate(conn, flagged_id)
    assert [r["id"] for r in db.fetch_transactions(conn)] == [original_id]
    assert not remove_duplicate(conn, 999)


def test_remove_all_removes_only_flagged_rows(conn):  # AC18, bulk
    rows = ["01/11/2026,X,-10.00"] * 3 + ["02/11/2026,Y,-5.00"]
    import_csv(conn, "a.csv", csv_bytes(*rows))
    ids = [r["id"] for r in db.fetch_transactions(conn)]
    assert remove_all_duplicates(conn, ids + [999]) == 2  # the 2 repeats of X, nothing else
    assert [r["id"] for r in db.fetch_transactions(conn)] == [ids[0], ids[3]]


def test_previous_import_of_the_same_file_is_found(conn):  # AC19
    data = (SAMPLE / "statement_bank_a_2026_11.csv").read_bytes()
    assert find_previous_import(conn, file_hash(data)) is None
    result = import_csv(conn, "nov.csv", data)
    earlier = find_previous_import(conn, file_hash(data))
    assert (earlier["id"], earlier["file_name"]) == (result.log_id, "nov.csv")
    other = (SAMPLE / "statement_bank_b_2026_10.csv").read_bytes()
    assert find_previous_import(conn, file_hash(other)) is None


def test_reimporting_anyway_flags_every_row(conn):  # AC18 + AC19 together
    data = (SAMPLE / "statement_bank_a_2026_11.csv").read_bytes()
    first = import_csv(conn, "nov.csv", data)
    duplicates_in_first = sum(f[2] for f in flags(conn))
    import_csv(conn, "nov.csv", data)
    assert sum(f[2] for f in flags(conn)) == duplicates_in_first + first.rows_ok
