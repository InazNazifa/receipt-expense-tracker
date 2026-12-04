"""Statement CSV import: read the file, guess which column is which, check every row,
mask card numbers, save the good rows and write the import log. Also saves a receipt
after the user has confirmed it (AC10)."""

import csv
import hashlib
import io
import re
import sqlite3
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field

from expenses import db
from expenses.categorise import categorise_transaction
from expenses.duplicates import flag_duplicates
from expenses.model import load_model
from expenses.validate import (
    MAX_AMOUNT_SEN,
    check_upload,
    mask_long_numbers,
    parse_amount,
    parse_date,
)

# Header names we recognise, after lower-casing and removing spaces and punctuation.
# Malay headers (tarikh, keterangan, jumlah) are included because local banks use them.
HEADER_NAMES = {
    "date": ["date", "transactiondate", "txndate", "postingdate", "postdate", "transdate",
             "valuedate", "tarikh"],
    "description": ["description", "details", "narrative", "particulars",
                    "transactiondescription", "merchant", "keterangan", "memo"],
    "amount": ["amount", "amountrm", "amountmyr", "transactionamount", "jumlah"],
    "debit": ["debit", "debitamount", "withdrawal", "withdrawals", "moneyout"],
    "credit": ["credit", "creditamount", "deposit", "deposits", "moneyin"],
}


class ImportProblem(ValueError):
    """A problem with the whole file (not one row). The message is shown to the user."""


@dataclass
class ColumnMapping:
    """Which CSV column holds each field. Use either `amount`, or `debit` and/or `credit`."""

    date: str | None = None
    description: str | None = None
    amount: str | None = None
    debit: str | None = None
    credit: str | None = None

    def missing(self) -> list[str]:
        """Names of required fields that have no column yet."""
        missing = []
        if not self.date:
            missing.append("date")
        if not self.description:
            missing.append("description")
        if not (self.amount or self.debit or self.credit):
            missing.append("amount (or debit/credit)")
        return missing


class RowProblem(ValueError):
    """Why one row was rejected. The message is the detailed reason shown beside the row,
    with the bad value (masked); `kind` is the short reason counted in the import log."""

    def __init__(self, kind: str, detail: str):
        super().__init__(detail)
        self.kind = kind


@dataclass
class RejectedRow:
    row_number: int  # line number in the file; the header is line 1
    reason: str  # detailed, e.g. "amount 'abc' is not a number"
    raw: list[str]
    kind: str  # short, e.g. "non-numeric amount"; used by summarise_reasons


@dataclass
class ImportResult:
    file_name: str
    file_hash: str
    data_rows: int
    transactions: list[db.Transaction] = field(default_factory=list)
    rejected: list[RejectedRow] = field(default_factory=list)
    log_id: int | None = None

    @property
    def rows_ok(self) -> int:
        return len(self.transactions)

    @property
    def rows_rejected(self) -> int:
        return len(self.rejected)


def read_csv(text: str) -> tuple[list[str], list[tuple[int, list[str]]]]:
    """Split CSV text into the header and (line number, values) for each data row.
    Completely blank lines are skipped and not counted as data rows."""
    reader = csv.reader(io.StringIO(text))
    header = None
    rows = []
    for values in reader:
        if not any(v.strip() for v in values):
            continue
        if header is None:
            header = [v.strip() for v in values]
        else:
            rows.append((reader.line_num, values))
    if header is None:
        raise ImportProblem("The file is empty.")
    if not rows:
        raise ImportProblem("The file has a header row but no data rows.")
    return header, rows


def read_upload(file_name: str, data: bytes) -> tuple[list[str], list[tuple[int, list[str]]]]:
    """Check the uploaded file and split it into header and rows. Raises ImportProblem.
    The Upload page calls this to show the mapping before importing."""
    try:
        text = check_upload(file_name, data)
    except ValueError as problem:
        raise ImportProblem(str(problem)) from None
    return read_csv(text)


def _normalise(header: str) -> str:
    return re.sub(r"[^a-z0-9]", "", header.lower())


def guess_mapping(header: list[str]) -> ColumnMapping:
    """Guess the mapping from header names: exact matches first, then partial matches.
    The user can change the guess before importing (AC2)."""
    normalised = {name: _normalise(name) for name in header}
    used = set()
    guesses = {}
    for target, known_names in HEADER_NAMES.items():
        guesses[target] = _find_column(normalised, known_names, used)
    mapping = ColumnMapping(**guesses)
    if mapping.amount and (mapping.debit or mapping.credit):
        # A file with one amount column has no debit/credit columns; prefer the amount.
        mapping.debit = mapping.credit = None
    return mapping


def _find_column(normalised: dict[str, str], known_names: list[str], used: set) -> str | None:
    for exact in (True, False):
        for known in known_names:
            for original, norm in normalised.items():
                if original in used:
                    continue
                if (norm == known) if exact else (known in norm):
                    used.add(original)
                    return original
    return None


def apply_mapping(
    header: list[str], rows: list[tuple[int, list[str]]], mapping: ColumnMapping
) -> tuple[list[db.Transaction], list[RejectedRow]]:
    """Check each row and turn the good ones into transactions. Each bad row gets exactly
    one reason, so rows_ok + rows_rejected always equals the number of data rows (AC3)."""
    missing = mapping.missing()
    if missing:
        raise ImportProblem(
            f"Could not find a column for: {', '.join(missing)}. "
            f"Columns in the file: {', '.join(header)}. Please choose them by hand."
        )
    chosen = [mapping.date, mapping.description, mapping.amount, mapping.debit, mapping.credit]
    unknown = [c for c in chosen if c and c not in header]
    if unknown:
        raise ImportProblem(f"Column not in the file: {', '.join(unknown)}.")
    position = {name: i for i, name in enumerate(header)}
    transactions, rejected = [], []
    for line_number, values in rows:
        try:
            transactions.append(_row_to_transaction(values, len(header), position, mapping))
        except RowProblem as problem:
            rejected.append(RejectedRow(line_number, str(problem), values, problem.kind))
    return transactions, rejected


def _row_to_transaction(
    values: list[str], expected_columns: int, position: dict[str, int], mapping: ColumnMapping
) -> db.Transaction:
    if len(values) != expected_columns:
        raise RowProblem("wrong number of columns", "wrong number of columns "
                         f"(expected {expected_columns}, found {len(values)})")

    def cell(column: str | None) -> str:
        return values[position[column]].strip() if column else ""

    txn_date = _date_from_cell(cell(mapping.date))
    description = " ".join(mask_long_numbers(cell(mapping.description)).split())
    if not description:
        raise RowProblem("empty description", "description is empty")
    amount_sen = _amount_from_row(cell(mapping.amount), cell(mapping.debit),
                                  cell(mapping.credit), mapping)
    # The statement has no separate merchant field, so the cleaned description is used.
    # Categorisation (issue #2) matches its rules against this text.
    return db.Transaction(txn_date=txn_date, merchant=description, description=description,
                          amount_sen=amount_sen)


def _shown(value: str) -> str:
    """A cell value for a message: card numbers masked (AC31), long text cut short."""
    value = mask_long_numbers(value)
    return f"'{value[:40]}...'" if len(value) > 40 else f"'{value}'"


def _date_from_cell(value: str) -> str:
    if not value:
        raise RowProblem("bad date", "date is empty")
    try:
        return parse_date(value)
    except ValueError:
        raise RowProblem("bad date", f"date {_shown(value)} is not a valid date "
                         "(use DD/MM/YYYY, YYYY-MM-DD or DD-Mon-YYYY)") from None


def _amount_from_cell(value: str, label: str) -> int:
    try:
        return parse_amount(value)
    except ValueError as problem:
        kind = str(problem)  # parse_amount's short reason
        detail = {
            "missing amount": f"{label} is empty",
            "non-numeric amount": f"{label} {_shown(value)} is not a number",
            "amount out of range": f"{label} {_shown(value)} is more than RM 99,999,999.99",
        }[kind]
        raise RowProblem(kind, detail) from None


def _amount_from_row(amount: str, debit: str, credit: str, mapping: ColumnMapping) -> int:
    if mapping.amount:
        return _amount_from_cell(amount, "amount")
    # Debit/credit files: money out is in the debit column, money in is in the credit
    # column. Some banks fill the unused column with 0.00, so treat it as zero.
    if not debit and not credit:
        raise RowProblem("missing amount", "debit and credit are both empty")
    debit_sen = abs(_amount_from_cell(debit, "debit")) if debit else 0
    credit_sen = abs(_amount_from_cell(credit, "credit")) if credit else 0
    return credit_sen - debit_sen


def summarise_reasons(rejected: list[RejectedRow]) -> str:
    """'bad date: 2; empty description: 1', or 'none' when nothing was rejected."""
    counts = Counter(r.kind for r in rejected)  # short kinds, so values do not split groups
    return "; ".join(f"{reason}: {n}" for reason, n in counts.most_common()) or "none"


def categorise_with_model(conn: sqlite3.Connection, txn: db.Transaction) -> db.Transaction:
    """The default categorise step: rules first, then the shipped model (AC15), else Other.
    If models/categoriser.joblib is missing, load_model gives None and this is rules only."""
    return categorise_transaction(conn, txn, load_model())


def file_hash(data: bytes) -> str:
    """SHA-256 of the file's bytes: the same content always gives the same hash (AC19)."""
    return hashlib.sha256(data).hexdigest()


def import_csv(
    conn: sqlite3.Connection,
    file_name: str,
    data: bytes,
    mapping: ColumnMapping | None = None,
    categorise: Callable[[sqlite3.Connection, db.Transaction], db.Transaction] | None = (
        categorise_with_model
    ),
) -> ImportResult:
    """Import a statement CSV. File-level problems raise ImportProblem and save nothing.
    Otherwise good rows are saved, bad rows are returned with reasons, and one import_log
    row is written, all in one database transaction.

    `categorise` receives each transaction before saving and returns it with the category
    fields filled in; the default is the rules in categorise.py then the model (AC12, AC13,
    AC15); pass categorise_transaction for rules only. Pass None to
    save rows uncategorised. Every row is checked for possible duplicates (AC18). The caller
    checks duplicates.find_previous_import first to warn about a re-imported file (AC19)."""
    header, rows = read_upload(file_name, data)
    if mapping is None:
        mapping = guess_mapping(header)
    transactions, rejected = apply_mapping(header, rows, mapping)

    result = ImportResult(file_name=file_name, file_hash=file_hash(data),
                          data_rows=len(rows), transactions=transactions, rejected=rejected)
    for t in transactions:
        t.file_hash = result.file_hash
    if categorise is not None:
        result.transactions = [categorise(conn, t) for t in transactions]
    flag_duplicates(conn, result.transactions)

    with conn:  # commit everything together, or nothing if an error happens
        db.insert_transactions(conn, result.transactions)
        result.log_id = db.insert_import_log(conn, file_name, result.file_hash, result.rows_ok,
                                             result.rows_rejected, summarise_reasons(rejected))
    return result


def save_confirmed_receipt(
    conn: sqlite3.Connection,
    merchant: str,
    txn_date: str,
    total_sen: int,
    categorise: Callable[[sqlite3.Connection, db.Transaction], db.Transaction] | None = (
        categorise_with_model
    ),
) -> db.Transaction:
    """Save one receipt the user has confirmed on the form (AC10). The screen calls this
    only when the user presses Confirm; reading a receipt never saves anything by itself.

    Takes the values from the form, not the parser's guesses: merchant text, an ISO date
    (YYYY-MM-DD, or a datetime.date) and the total paid in sen (positive). Raises
    ValueError with a message if a value is missing or wrong. The receipt is saved as
    spending (negative amount) with source 'receipt', categorised and checked for
    duplicates like a statement row. The image itself is never passed in or stored."""
    merchant = " ".join(mask_long_numbers(merchant or "").split())
    if not merchant:
        raise ValueError("Please enter the merchant.")
    if not txn_date:
        raise ValueError("Please enter the date.")
    try:
        iso_date = parse_date(str(txn_date))
    except ValueError:
        raise ValueError("The date is not valid. Use YYYY-MM-DD.") from None
    if isinstance(total_sen, bool) or not isinstance(total_sen, int):
        # ValueError, not TypeError: the screen shows every ValueError message to the user.
        raise ValueError("Please enter the total.")  # noqa: TRY004
    if not 0 < total_sen <= MAX_AMOUNT_SEN:
        raise ValueError("The total must be more than RM 0.00 and at most RM 99,999,999.99.")

    txn = db.Transaction(txn_date=iso_date, merchant=merchant, description=merchant,
                         amount_sen=-total_sen, source="receipt")
    if categorise is not None:
        txn = categorise(conn, txn)
    flag_duplicates(conn, [txn])
    with conn:
        db.insert_transactions(conn, [txn])
    return txn
