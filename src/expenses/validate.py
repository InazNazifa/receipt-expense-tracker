"""Input checks: uploaded files, dates, amounts, and masking of card/account numbers.

Every function here either returns a clean value or raises ValueError with a short,
plain-language reason that can be shown to the user.
"""

import re
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

MAX_FILE_BYTES = 5 * 1024 * 1024  # AC1: 5 MB
MAX_AMOUNT_SEN = 9_999_999_999  # RM 99,999,999.99, the largest amount we accept (AC4)
DATE_FORMATS = ("%d/%m/%Y", "%Y-%m-%d", "%d-%b-%Y")  # day-first only (AC4)

# A plain number ("1234.50") or one with comma thousands separators ("1,234.50").
_NUMBER = re.compile(r"^(\d+|\d{1,3}(,\d{3})+)(\.\d+)?$")
# 12 or more digits, optionally separated by single spaces or dashes ("4111 1111 ...").
_LONG_DIGITS = re.compile(r"\d(?:[ -]?\d){11,}")


def check_upload(file_name: str, data: bytes) -> str:
    """Check an uploaded CSV file and return its text. Raises ValueError if unusable."""
    if Path(file_name).suffix.lower() != ".csv":
        raise ValueError(f"'{file_name}' is not a .csv file. Please upload a CSV statement.")
    if len(data) > MAX_FILE_BYTES:
        raise ValueError(too_big_message(len(data)))
    if not data.strip():
        raise ValueError("The file is empty.")
    # Text files never contain NUL bytes; programs, images and zip files almost always do.
    if b"\x00" in data:
        raise ValueError("The file does not look like a text CSV (it contains binary data).")
    try:
        return data.decode("utf-8-sig")  # utf-8-sig also removes Excel's byte-order mark
    except UnicodeDecodeError:
        pass
    try:
        return data.decode("cp1252")  # older Windows/Excel exports
    except UnicodeDecodeError:
        raise ValueError(
            "The file does not look like a text CSV (unreadable characters)."
        ) from None


def too_big_message(size_bytes: int) -> str:
    """Size message for a file over MAX_FILE_BYTES. Two decimals, so a file just over the
    limit reads "5.01 MB", not "5.0 MB" (which looked like it was within the limit)."""
    return f"The file is over the 5 MB limit ({size_bytes / (1024 * 1024):.2f} MB)."


def parse_amount(text: str) -> int:
    """Turn an amount like 'RM 1,234.50', '-45.00' or '(45.00)' into integer sen."""
    cleaned = "".join(re.sub(r"(?i)rm|myr", "", text).split())  # drop currency and spaces
    if not cleaned:
        raise ValueError("missing amount")

    negative = False
    if cleaned.startswith("(") and cleaned.endswith(")"):  # accounting style negative
        negative = True
        cleaned = cleaned[1:-1]
    if cleaned.startswith("-"):
        negative = True
        cleaned = cleaned[1:]
    elif cleaned.startswith("+"):
        cleaned = cleaned[1:]
    if not cleaned:  # "()" or "-" alone: nothing there, same reason as an empty cell
        raise ValueError("missing amount")

    if not _NUMBER.match(cleaned):
        raise ValueError("non-numeric amount")
    # Decimal avoids float rounding errors; half-up is the usual money rounding.
    ringgit = Decimal(cleaned.replace(",", ""))
    sen = int((ringgit * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))

    if sen > MAX_AMOUNT_SEN:
        raise ValueError("amount out of range")
    return -sen if negative else sen


def parse_date(text: str) -> str:
    """Read a day-first date (DD/MM/YYYY, YYYY-MM-DD or DD-Mon-YYYY) as an ISO date."""
    value = text.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError("bad date")


def mask_long_numbers(text: str) -> str:
    """Mask runs of 12+ digits (card or account numbers), keeping the last 4 digits (AC31)."""
    return _LONG_DIGITS.sub(_mask_match, text)


def _mask_match(match: re.Match) -> str:
    run = match.group()
    digits_seen = 0
    total_digits = sum(ch.isdigit() for ch in run)
    masked = []
    for ch in run:
        if ch.isdigit():
            digits_seen += 1
            masked.append(ch if digits_seen > total_digits - 4 else "*")
        else:
            masked.append(ch)  # keep the spaces or dashes between digit groups
    return "".join(masked)
