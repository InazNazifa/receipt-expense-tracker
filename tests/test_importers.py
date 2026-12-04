import csv
from pathlib import Path

import pytest

from expenses import db
from expenses.importers import (
    ColumnMapping,
    ImportProblem,
    guess_mapping,
    import_csv,
    read_csv,
)

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample"


@pytest.fixture
def conn():
    connection = db.connect(":memory:")
    yield connection
    connection.close()


def sample_bytes(name: str) -> bytes:
    return (SAMPLE / name).read_bytes()


def data_row_count(name: str) -> int:
    """Count data rows independently of the importer: non-blank lines minus the header."""
    lines = (SAMPLE / name).read_text(encoding="utf-8").splitlines()
    return sum(1 for line in lines if line.strip()) - 1


# --- AC2: three header variants ----------------------------------------------------


def test_guess_bank_a_headers():
    assert guess_mapping(["Date", "Description", "Amount"]) == ColumnMapping(
        date="Date", description="Description", amount="Amount")


def test_guess_bank_b_debit_credit_headers():
    assert guess_mapping(["Transaction Date", "Details", "Debit", "Credit"]) == ColumnMapping(
        date="Transaction Date", description="Details", debit="Debit", credit="Credit")


def test_guess_bank_c_headers():
    assert guess_mapping(["Posting Date", "Narrative", "Amount (RM)"]) == ColumnMapping(
        date="Posting Date", description="Narrative", amount="Amount (RM)")


def test_guess_malay_headers():
    assert guess_mapping(["Tarikh", "Keterangan", "Jumlah"]) == ColumnMapping(
        date="Tarikh", description="Keterangan", amount="Jumlah")


@pytest.mark.parametrize(
    "name",
    ["statement_bank_a_2026_11.csv", "statement_bank_b_2026_10.csv",
     "statement_bank_c_2026_09.csv"],
)
def test_each_sample_statement_imports_every_row(conn, name):
    result = import_csv(conn, name, sample_bytes(name))
    assert result.rows_rejected == 0
    assert result.rows_ok == data_row_count(name)
    assert len(db.fetch_transactions(conn)) == result.rows_ok


def test_three_formats_give_the_same_amounts_as_the_tidy_history(conn):
    """Bank A/B/C hold Nov/Oct/Sep; their totals must equal transactions.csv per month."""
    with (SAMPLE / "transactions.csv").open(encoding="utf-8") as f:
        history = list(csv.DictReader(f))
    for name, month in [("statement_bank_a_2026_11.csv", "2026-11"),
                        ("statement_bank_b_2026_10.csv", "2026-10"),
                        ("statement_bank_c_2026_09.csv", "2026-09")]:
        result = import_csv(conn, name, sample_bytes(name))
        expected = sum(int(r["amount_sen"]) for r in history if r["txn_date"].startswith(month))
        assert sum(t.amount_sen for t in result.transactions) == expected
        assert all(t.txn_date.startswith(month) for t in result.transactions)


def test_user_can_override_the_guessed_mapping(conn):
    data = b"When,What,Out,In\n01/11/2026,KOPITIAM,12.50,\n02/11/2026,GAJI,,5800.00\n"
    mapping = ColumnMapping(date="When", description="What", debit="Out", credit="In")
    result = import_csv(conn, "custom.csv", data, mapping=mapping)
    assert [t.amount_sen for t in result.transactions] == [-1250, 580000]


def test_debit_credit_with_zero_in_unused_column(conn):
    data = b"Date,Details,Debit,Credit\n01/11/2026,KOPITIAM,12.50,0.00\n"
    result = import_csv(conn, "zeros.csv", data)
    assert result.transactions[0].amount_sen == -1250


# --- AC3 and AC4: row checks, reasons and counts ------------------------------------


def test_bad_rows_file(conn):
    result = import_csv(conn, "bad_rows.csv", sample_bytes("bad_rows.csv"))
    kinds = {r.row_number: r.kind for r in result.rejected}
    assert kinds == {
        3: "bad date",
        4: "bad date",
        5: "empty description",
        6: "non-numeric amount",
        7: "amount out of range",
        8: "wrong number of columns",
        9: "missing amount",
    }
    # The reason shown beside each row names the bad value, so the user can fix it.
    formats = "(use DD/MM/YYYY, YYYY-MM-DD or DD-Mon-YYYY)"
    reasons = {r.row_number: r.reason for r in result.rejected}
    assert reasons == {
        3: f"date '31/02/2026' is not a valid date {formats}",
        4: f"date '2026/11/04' is not a valid date {formats}",
        5: "description is empty",
        6: "amount 'abc' is not a number",
        7: "amount '-100,000,000.00' is more than RM 99,999,999.99",
        8: "wrong number of columns (expected 3, found 2)",
        9: "amount is empty",
    }
    assert result.rows_ok == 6
    assert result.rows_ok + result.rows_rejected == data_row_count("bad_rows.csv") == 13


def test_bad_rows_good_values_are_parsed(conn):
    result = import_csv(conn, "bad_rows.csv", sample_bytes("bad_rows.csv"))
    saved = [(t.txn_date, t.amount_sen) for t in result.transactions]
    assert saved == [
        ("2026-11-03", -1250),
        ("2026-11-10", 990),  # RM 9.90, YYYY-MM-DD
        ("2026-11-11", -12345),  # (123.45), DD-Mon-YYYY
        ("2026-11-12", -9_999_999_999),  # -99,999,999.99
        ("2026-11-13", 580000),  # 5,800.00
        ("2026-11-14", -25000),
    ]


def test_blank_lines_are_not_counted_as_data_rows(conn):
    data = b"Date,Description,Amount\n\n01/11/2026,KOPITIAM,-5.00\n\n"
    result = import_csv(conn, "blank.csv", data)
    assert (result.data_rows, result.rows_ok, result.rows_rejected) == (1, 1, 0)


def test_quoted_description_with_comma(conn):
    data = b'Date,Description,Amount\n01/11/2026,"KEDAI A, B & C",-5.00\n'
    result = import_csv(conn, "quoted.csv", data)
    assert result.transactions[0].description == "KEDAI A, B & C"


# --- AC31: masked before saving -----------------------------------------------------


def test_card_number_is_masked_in_the_database(conn):
    import_csv(conn, "bad_rows.csv", sample_bytes("bad_rows.csv"))
    saved = [row["description"] for row in db.fetch_transactions(conn)]
    assert "CARD ************1111 PAYMENT" in saved
    assert not any("4111111111111111" in text for text in saved)
    assert not any("4111111111111111" in row["merchant"] for row in db.fetch_transactions(conn))


# --- AC5: import log ----------------------------------------------------------------


def test_import_writes_one_log_row(conn):
    result = import_csv(conn, "bad_rows.csv", sample_bytes("bad_rows.csv"))
    log = db.fetch_import_log(conn)
    assert len(log) == 1
    row = log[0]
    assert row["id"] == result.log_id
    assert row["file_name"] == "bad_rows.csv"
    assert (row["rows_ok"], row["rows_rejected"]) == (6, 7)
    assert row["reason_summary"].startswith("bad date: 2")
    assert "wrong number of columns: 1" in row["reason_summary"]
    assert row["imported_at"]  # filled in by the database
    assert len(row["file_hash"]) == 64  # SHA-256 in hex


def test_clean_import_logs_reason_none(conn):
    import_csv(conn, "a.csv", sample_bytes("statement_bank_a_2026_11.csv"))
    assert db.fetch_import_log(conn)[0]["reason_summary"] == "none"


# --- AC1 and AC6: file-level problems save nothing ----------------------------------


@pytest.mark.parametrize(
    "name, data, message",
    [
        ("empty.csv", b"", "empty"),
        ("blank.csv", b"\n\n", "empty"),
        ("header.csv", b"Date,Description,Amount\n", "header row but no data rows"),
        ("nodate.csv", b"Description,Amount\nKOPITIAM,-5.00\n", "date"),
        ("noamount.csv", b"Date,Description\n01/11/2026,KOPITIAM\n", "amount"),
        ("big.csv", b"a" * (5 * 1024 * 1024 + 1), "5 MB"),
        ("statement.txt", b"Date,Description,Amount\n", ".csv"),
        ("fake.csv", b"MZ\x90\x00\x03\x00", "binary"),
    ],
)
def test_file_problems_give_message_and_save_nothing(conn, name, data, message):
    with pytest.raises(ImportProblem, match=message):
        import_csv(conn, name, data)
    assert db.fetch_transactions(conn) == []
    assert db.fetch_import_log(conn) == []


def test_missing_column_message_lists_the_columns_found(conn):
    with pytest.raises(ImportProblem) as problem:
        import_csv(conn, "x.csv", b"Description,Amount\nKOPITIAM,-5.00\n")
    assert "Columns in the file: Description, Amount" in str(problem.value)


def test_mapping_to_a_column_that_does_not_exist(conn):
    mapping = ColumnMapping(date="Nope", description="Description", amount="Amount")
    with pytest.raises(ImportProblem, match="Column not in the file: Nope"):
        import_csv(conn, "x.csv", b"Date,Description,Amount\n01/11/2026,A,-1.00\n", mapping)


def test_read_csv_returns_line_numbers():
    header, rows = read_csv("Date,Amount\n01/11/2026,1\n\n02/11/2026,2\n")
    assert header == ["Date", "Amount"]
    assert [line for line, _ in rows] == [2, 4]


# --- Hook for issue #2 --------------------------------------------------------------


def test_categorise_hook_runs_before_saving(conn):
    def everything_is_food(_conn, txn):
        txn.category_id, txn.confidence, txn.category_source = 1, 0.9, "rule"
        return txn

    import_csv(conn, "a.csv", sample_bytes("bad_rows.csv"), categorise=everything_is_food)
    rows = db.fetch_transactions(conn)
    assert {(r["category_id"], r["category_source"]) for r in rows} == {(1, "rule")}


def test_bad_value_in_a_reason_is_masked_and_cut_short(conn):  # AC31 on screen
    data = (b"Date,Description,Amount\n"
            b"4111111111111111,SHOP,1.00\n"
            b"01/11/2026,SHOP," + b"x" * 100 + b"\n")
    reasons = [r.reason for r in import_csv(conn, "m.csv", data).rejected]
    assert reasons[0].startswith("date '************1111' is not a valid date")
    assert "4111111111111111" not in reasons[0]
    assert reasons[1] == "amount '" + "x" * 40 + "...' is not a number"


def test_empty_looking_amounts_give_one_reason(conn):
    data = b"Date,Description,Amount\n01/11/2026,A,\n02/11/2026,B,()\n03/11/2026,C,RM\n"
    rejected = import_csv(conn, "e.csv", data).rejected
    assert {r.kind for r in rejected} == {"missing amount"}
    assert {r.reason for r in rejected} == {"amount is empty"}


def test_debit_credit_reasons_name_the_column(conn):
    data = b"Date,Details,Debit,Credit\n01/11/2026,A,,\n02/11/2026,B,abc,\n"
    reasons = [r.reason for r in import_csv(conn, "dc.csv", data).rejected]
    assert reasons == ["debit and credit are both empty", "debit 'abc' is not a number"]

