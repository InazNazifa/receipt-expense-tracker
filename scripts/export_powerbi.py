"""Write the star-schema CSVs the Power BI report reads (AC34). Deterministic.

Run from the repo root:  python scripts/export_powerbi.py

Reads data/sample/transactions.csv and writes to powerbi/data/:
- fact_transactions.csv  one row per spending transaction (debits only)
- dim_category.csv       the 10 categories, same ids as sql/schema.sql
- dim_merchant.csv       one row per merchant, keys in alphabetical order
- budgets.csv            made-up monthly limit per category, one row per category per month

Sign convention: in the fact table `amount_rm` is spend as a positive number. Credits
(salary, refunds) are left out, as the app's spend totals leave them out (requirements
assumption 7). So the sum of `amount_rm` for a month equals the app's spend for that month.
Money is converted from integer sen to text with two decimals, never through floats.
"""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "sample" / "transactions.csv"
OUT_DIR = ROOT / "powerbi" / "data"

# Same ids as the categories table in sql/schema.sql (a test checks this).
CATEGORY_KEYS = {
    "Food": 1, "Groceries": 2, "Transport": 3, "Utilities": 4, "Housing": 5,
    "Health": 6, "Shopping": 7, "Entertainment": 8, "Education": 9, "Other": 10,
}

# Made-up monthly budget per category in RM, the same every month. Set near the sample's
# typical spend so some months are over budget and some under. The app's budget demo
# can reuse powerbi/data/budgets.csv.
MONTHLY_BUDGET_RM = {
    "Food": 2000, "Groceries": 1300, "Transport": 1300, "Utilities": 520, "Housing": 1700,
    "Health": 450, "Shopping": 1500, "Entertainment": 600, "Education": 500, "Other": 750,
}


def sen_to_rm(sen: int) -> str:
    """Integer sen to 'RM' text with two decimals: 150000 -> '1500.00'."""
    sign = "-" if sen < 0 else ""
    whole, cents = divmod(abs(sen), 100)
    return f"{sign}{whole}.{cents:02d}"


def build_tables(transactions: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Turn the tidy transactions file into the four Power BI tables."""
    txns = transactions.reset_index(drop=True)
    txns["txn_id"] = txns.index + 1  # row number in transactions.csv (header not counted)

    merchants = sorted(txns["merchant"].unique())
    merchant_keys = {name: key for key, name in enumerate(merchants, start=1)}

    spend = txns[txns["amount_sen"] < 0]
    fact = pd.DataFrame({
        "txn_id": spend["txn_id"],
        "date": spend["txn_date"],
        "merchant_key": spend["merchant"].map(merchant_keys),
        "category_key": spend["category"].map(CATEGORY_KEYS),
        "amount_rm": (-spend["amount_sen"]).map(sen_to_rm),
    })

    dim_category = pd.DataFrame(
        {"category_key": list(CATEGORY_KEYS.values()), "category": list(CATEGORY_KEYS)}
    )
    dim_merchant = pd.DataFrame(
        {"merchant_key": list(merchant_keys.values()), "merchant": list(merchant_keys)}
    )

    months = sorted(pd.to_datetime(txns["txn_date"]).dt.strftime("%Y-%m-01").unique())
    budgets = pd.DataFrame(
        [
            {"month_start": month, "category_key": CATEGORY_KEYS[name],
             "budget_rm": sen_to_rm(rm * 100)}
            for month in months
            for name, rm in MONTHLY_BUDGET_RM.items()
        ]
    )
    return {
        "fact_transactions": fact,
        "dim_category": dim_category,
        "dim_merchant": dim_merchant,
        "budgets": budgets,
    }


def main(out_dir: Path = OUT_DIR) -> None:
    transactions = pd.read_csv(SOURCE, dtype={"amount_rm": str})
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, table in build_tables(transactions).items():
        table.to_csv(out_dir / f"{name}.csv", index=False, lineterminator="\n")
        print(f"{name}.csv: {len(table)} rows")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else OUT_DIR)
