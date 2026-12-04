import csv
import io

import pandas as pd

from expenses import db, export, reports
from expenses.importers import import_csv


def exported_rows(rows: list[str]) -> list[dict]:
    conn = db.connect(":memory:")
    data = ("Date,Description,Amount\n" + "\n".join(rows) + "\n").encode()
    import_csv(conn, "x.csv", data)
    text = export.to_csv_bytes(reports.load_transactions(conn)).decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(text)))


def test_every_field_is_exported():  # AC25
    rows = exported_rows(["01/11/2026,Restoran Selera,-12.50"])
    assert list(rows[0]) == export.EXPORT_COLUMNS
    for field in ["id", "txn_date", "merchant", "description", "amount_rm", "amount_sen",
                  "category", "confidence", "category_source", "source", "is_duplicate_flag"]:
        assert field in rows[0]
    assert rows[0]["amount_rm"] == "-12.50" and rows[0]["amount_sen"] == "-1250"


def test_amounts_round_trip_to_the_same_sen():  # AC25
    amounts = ["-0.01", "-0.10", "-1234.50", "99999999.99", "-99999999.99", "0.05"]
    rows = exported_rows([f"01/11/2026,Shop {i},{a}" for i, a in enumerate(amounts)])
    for row in rows:
        assert export.sen_to_rm(int(row["amount_sen"])) == row["amount_rm"]
        rm = row["amount_rm"]
        assert int(rm.replace(".", "").replace("-", "")) * (-1 if rm[0] == "-" else 1) == int(
            row["amount_sen"])


def test_formula_text_is_escaped_numbers_are_not():  # AC26
    rows = exported_rows(['01/11/2026,"=HYPERLINK(""http://x"",""y"")",-10.00',
                          "01/11/2026,+601234,-1.00", "01/11/2026,@SUM(A1),-1.00",
                          "01/11/2026,-minus shop,-1.00", "01/11/2026,Plain Shop,-1.00"])
    merchants = [r["merchant"] for r in rows]
    assert merchants == ["'=HYPERLINK(\"http://x\",\"y\")", "'+601234", "'@SUM(A1)",
                         "'-minus shop", "Plain Shop"]
    assert [r["description"] for r in rows] == merchants
    assert all(r["amount_rm"].startswith("-") for r in rows)  # negative amounts untouched


def test_escape_formula_tab_and_carriage_return():
    assert export.escape_formula("\t=1") == "'\t=1"
    assert export.escape_formula("\r=1") == "'\r=1"
    assert export.escape_formula("a=1") == "a=1"


def test_row_count_matches_rows_given():  # AC25
    conn = db.connect(":memory:")
    import_csv(conn, "x.csv", b"Date,Description,Amount\n01/11/2026,A,-1\n02/11/2026,B,-2\n")
    df = reports.load_transactions(conn)
    one = df[df["merchant"] == "B"]
    back = pd.read_csv(io.BytesIO(export.to_csv_bytes(one)), encoding="utf-8-sig")
    assert len(back) == 1 and back.loc[0, "amount_sen"] == -200
