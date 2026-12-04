"""Find the merchant, date and total in a receipt's text (AC9).

Regular expressions and simple rules only. Anything not found is left as None so the
user fills it in on the confirm form; a wrong guess is worse than a blank.
"""

import re
from dataclasses import dataclass

from expenses.validate import mask_long_numbers, parse_amount, parse_date

# An amount with exactly two decimals, e.g. "12.50", "1,234.50". Whole numbers are not
# matched, so quantities, phone numbers and "TOTAL ITEMS: 3" are never read as money.
AMOUNT = re.compile(r"(?<![\d.,])(\d{1,3}(?:,\d{3})+|\d+)\.(\d{2})(?![\d.])")
TOTAL_WORDS = re.compile(r"\b(GRAND\s*TOTAL|TOTAL|JUMLAH)\b", re.IGNORECASE)
# Lines that mention a total word but are not the amount paid. "JUMLAH KECIL" is Malay
# for subtotal; BAKI is change and TUNAI is cash.
NOT_TOTAL_WORDS = re.compile(r"SUB\s*-?\s*TOTAL|KECIL|CHANGE|BAKI|TUNAI|CASH", re.IGNORECASE)

# Dates in the order they appear: DD/MM/YYYY, DD-MM-YY, DD.MM.YYYY, YYYY-MM-DD,
# "05-Nov-2026" and "05 Nov 2026". Always read day first (AC9).
DATE = re.compile(
    r"\b(?P<iso>\d{4}-\d{2}-\d{2})\b"
    r"|\b(?P<day>\d{1,2})[/.\-](?P<month>\d{1,2})[/.\-](?P<year>\d{4}|\d{2})\b"
    r"|\b(?P<nday>\d{1,2})[ \-](?P<mon>[A-Za-z]{3})[A-Za-z]*[ \-,]+(?P<nyear>\d{4})\b"
)

# Header lines that are not the merchant's name.
NOT_MERCHANT = re.compile(
    r"^(simplified\s+)?tax\s+invoice$|^invoice$|^(official\s+)?receipt$|^resit"
    r"|^cash\s+(bill|sale)$|^welcome|^selamat\s+datang|^copy$",
    re.IGNORECASE,
)


@dataclass
class ReceiptDraft:
    """What the parser found, for the user to check before anything is saved (AC10)."""

    merchant: str | None
    txn_date: str | None  # ISO date YYYY-MM-DD
    total_sen: int | None  # positive: the amount paid
    raw_text: str


def parse_receipt(text: str) -> ReceiptDraft:
    lines = [" ".join(line.split()) for line in text.splitlines()]
    lines = [line for line in lines if line]
    return ReceiptDraft(merchant=find_merchant(lines), txn_date=find_date(text),
                        total_sen=find_total(lines), raw_text=text)


def find_total(lines: list[str]) -> int | None:
    """The amount beside TOTAL, GRAND TOTAL or JUMLAH, ignoring subtotal, cash and change
    lines. If several lines qualify (total before and after tax or rounding), the largest
    amount is the one paid. If the amount is on the next line (common in OCR), use that."""
    amounts = []
    for i, line in enumerate(lines):
        if not TOTAL_WORDS.search(line) or NOT_TOTAL_WORDS.search(line):
            continue
        found = AMOUNT.findall(line)
        if not found and i + 1 < len(lines) and not TOTAL_WORDS.search(lines[i + 1]):
            found = AMOUNT.findall(lines[i + 1])
        if found:
            whole, cents = found[-1]  # the amount is at the end of the line
            amounts.append(parse_amount(f"{whole}.{cents}"))
    return max(amounts) if amounts else None


def find_date(text: str) -> str | None:
    """The first valid date in the text, read day first, as YYYY-MM-DD."""
    for match in DATE.finditer(text):
        if match["iso"]:
            candidate = match["iso"]
        elif match["day"]:
            year = match["year"]
            if len(year) == 2:
                year = "20" + year  # receipts are recent: '26' is 2026
            candidate = f"{match['day']}/{match['month']}/{year}"
        else:
            candidate = f"{match['nday']}-{match['mon']}-{match['nyear']}"
        try:
            return parse_date(candidate)  # also rejects impossible dates like 31/02
        except ValueError:
            continue
    return None


def find_merchant(lines: list[str]) -> str | None:
    """The first meaningful line: mostly letters, at least three of them, and not a
    header such as TAX INVOICE. Long digit runs are masked like statement text (AC31)."""
    for line in lines:
        letters = sum(ch.isalpha() for ch in line)
        if letters < 3 or letters < len(line.replace(" ", "")) / 2:
            continue
        if NOT_MERCHANT.search(line):
            continue
        return mask_long_numbers(line)
    return None
