"""The Power BI CSVs (AC34): committed files match the script, keys join, and Total Spend per
month equals the app's monthly spend."""

import importlib.util
from datetime import date
from decimal import Decimal
from pathlib import Path

import pandas as pd

from expenses import db
from expenses.forecast import monthly_spend

ROOT = Path(__file__).resolve().parents[1]
POWERBI_DATA = ROOT / "powerbi" / "data"


def load_exporter():
    spec = importlib.util.spec_from_file_location("export_powerbi",
                                                  ROOT / "scripts" / "export_powerbi.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(POWERBI_DATA / f"{name}.csv", dtype=str)


def test_script_reproduces_committed_files(tmp_path):
    load_exporter().main(tmp_path)
    written = sorted(p.name for p in tmp_path.glob("*.csv"))
    assert written == ["budgets.csv", "dim_category.csv", "dim_merchant.csv",
                       "fact_transactions.csv"]
    for name in written:
        assert (tmp_path / name).read_bytes() == (POWERBI_DATA / name).read_bytes(), name


def test_fact_month_totals_equal_app_monthly_spend():
    """AC34: Total Spend in Power BI (sum of amount_rm) equals the app's total per month."""
    transactions = pd.read_csv(ROOT / "data" / "sample" / "transactions.csv")
    app = monthly_spend(transactions, today=date(2026, 12, 4))

    fact = read("fact_transactions")
    sen = fact["amount_rm"].map(lambda rm: int(Decimal(rm) * 100))
    powerbi = sen.groupby(fact["date"].str[:7]).sum().sort_index()

    assert len(app) == 6
    assert powerbi.to_dict() == app.to_dict()


def test_fact_is_positive_spend_only():
    fact = read("fact_transactions")
    transactions = pd.read_csv(ROOT / "data" / "sample" / "transactions.csv")
    assert len(fact) == (transactions["amount_sen"] < 0).sum()
    assert (fact["amount_rm"].map(Decimal) > 0).all()
    assert fact["txn_id"].is_unique


def test_every_key_joins_to_a_dimension():
    fact, budgets = read("fact_transactions"), read("budgets")
    categories, merchants = read("dim_category"), read("dim_merchant")
    assert categories["category_key"].is_unique and merchants["merchant_key"].is_unique
    assert set(fact["category_key"]) <= set(categories["category_key"])
    assert set(fact["merchant_key"]) <= set(merchants["merchant_key"])
    assert set(budgets["category_key"]) <= set(categories["category_key"])


def test_category_keys_match_database_ids():
    conn = db.connect(":memory:")
    rows = conn.execute("SELECT id, name FROM categories").fetchall()
    assert {name: cat_id for cat_id, name in rows} == load_exporter().CATEGORY_KEYS


def test_budgets_cover_every_category_every_month():
    budgets = read("budgets")
    assert len(budgets) == 10 * 6
    assert sorted(budgets["month_start"].unique()) == [
        "2026-06-01", "2026-07-01", "2026-08-01", "2026-09-01", "2026-10-01", "2026-11-01"]
    assert not budgets.duplicated(["month_start", "category_key"]).any()
