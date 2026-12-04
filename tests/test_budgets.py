import pytest

from expenses import budgets, db
from expenses.importers import import_csv


@pytest.fixture
def conn():
    connection = db.connect(":memory:")
    yield connection
    connection.close()


def spend(conn, *amounts: str) -> None:
    lines = "\n".join(f"0{i + 1}/11/2026,Restoran Selera,{a}" for i, a in enumerate(amounts))
    import_csv(conn, f"{amounts}.csv", f"Date,Description,Amount\n{lines}\n".encode())


@pytest.mark.parametrize("text, sen", [("500", 50000), ("RM 1,250.50", 125050), ("0.01", 1)])
def test_parse_limit(text, sen):  # AC20
    assert budgets.parse_limit_rm(text) == sen


@pytest.mark.parametrize("text", ["0", "0.00", "-5", "abc", "", "1,00"])
def test_bad_limit_gives_message(text):  # AC20
    with pytest.raises(ValueError) as problem:
        budgets.parse_limit_rm(text)
    assert "RM" in str(problem.value)


def test_limit_is_stored_in_sen_and_replaced(conn):  # AC20
    budgets.set_budget(conn, "Food", "2026-11", 50000)
    budgets.set_budget(conn, "Food", "2026-11", 60000)
    assert [tuple(r) for r in db.fetch_budgets(conn, "2026-11")] == [("Food", 60000)]


@pytest.mark.parametrize("category, month", [("Nope", "2026-11"), ("Food", "2026-13"),
                                             ("Food", "Nov 2026")])
def test_bad_category_or_month_refused(conn, category, month):
    with pytest.raises(ValueError):
        budgets.set_budget(conn, category, month, 100)
    assert db.fetch_budgets(conn, "2026-11") == []


def test_status_under_limit(conn):  # AC20
    spend(conn, "-30.00", "-20.00", "100.00")  # the credit is not spend
    budgets.set_budget(conn, "Food", "2026-11", 10000)
    [s] = budgets.budget_status(conn, "2026-11")
    assert (s.spent_sen, s.remaining_sen, s.percent_used) == (5000, 5000, 50)
    assert s.text == "Spent RM 50.00 of RM 100.00, RM 50.00 left (50% used)"
    assert s.warning is None


def test_exactly_at_limit_does_not_warn(conn):  # AC21
    spend(conn, "-60.00", "-40.00")
    budgets.set_budget(conn, "Food", "2026-11", 10000)
    [s] = budgets.budget_status(conn, "2026-11")
    assert s.spent_sen == 10000 and s.warning is None and s.remaining_sen == 0


def test_over_limit_warns_in_words(conn):  # AC21
    spend(conn, "-60.00", "-40.01")
    budgets.set_budget(conn, "Food", "2026-11", 10000)
    [s] = budgets.budget_status(conn, "2026-11")
    assert s.warning == "Over budget by RM 0.01"
    assert s.remaining_sen == 0


def test_budget_with_no_spend(conn):
    budgets.set_budget(conn, "Health", "2026-11", 10000)
    [s] = budgets.budget_status(conn, "2026-11")
    assert s.spent_sen == 0 and s.warning is None
