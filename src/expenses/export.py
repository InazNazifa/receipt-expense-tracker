"""CSV export of the transactions shown (AC25) with spreadsheet formula escaping (AC26)."""

from decimal import Decimal

import pandas as pd

EXPORT_COLUMNS = ["id", "txn_date", "merchant", "description", "amount_rm", "amount_sen",
                  "category", "confidence", "category_source", "needs_review", "source",
                  "is_duplicate_flag", "file_hash", "created_at"]
TEXT_COLUMNS = ["merchant", "description"]
# A cell starting with one of these can run as a formula in Excel or Google Sheets.
# Tab and carriage return are added because spreadsheets also act on them (OWASP advice).
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def escape_formula(text: str) -> str:
    """Put a ' in front of text a spreadsheet would treat as a formula, so it shows as text."""
    return "'" + text if text.startswith(FORMULA_START) else text


def sen_to_rm(sen: int) -> str:
    """-1250 -> '-12.50'. Decimal, so the RM text reads back to exactly the same sen."""
    return str(Decimal(int(sen)).scaleb(-2))


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    """The rows given (already filtered by reports.filter_transactions), every field, as
    UTF-8 CSV with a byte-order mark so Excel shows Malay and other text correctly.
    Only the text columns are escaped; amounts are left as plain numbers."""
    out = df.copy()
    out["amount_rm"] = out["amount_sen"].map(sen_to_rm)
    for column in TEXT_COLUMNS:
        out[column] = out[column].map(escape_formula)
    return out[EXPORT_COLUMNS].to_csv(index=False).encode("utf-8-sig")
