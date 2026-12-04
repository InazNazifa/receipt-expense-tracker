import pytest

from expenses.validate import (
    MAX_FILE_BYTES,
    check_upload,
    mask_long_numbers,
    parse_amount,
    parse_date,
)

# --- AC1: file checks -------------------------------------------------------------


def test_good_csv_returns_text():
    assert check_upload("statement.CSV", b"Date,Description,Amount\n").startswith("Date")


def test_excel_byte_order_mark_is_removed():
    assert check_upload("s.csv", b"\xef\xbb\xbfDate,Amount\n").startswith("Date")


def test_oversize_file_rejected():
    # Just over the limit must not read "5.0 MB ... limit is 5 MB" (UAT dry run).
    with pytest.raises(ValueError, match=r"over the 5 MB limit \(5\.00 MB\)"):
        check_upload("big.csv", b"a" * (MAX_FILE_BYTES + 1))
    with pytest.raises(ValueError, match=r"over the 5 MB limit \(6\.00 MB\)"):
        check_upload("big.csv", b"a" * (6 * 1024 * 1024))


def test_file_of_exactly_5_mb_accepted():
    check_upload("ok.csv", b"a" * MAX_FILE_BYTES)


def test_wrong_extension_rejected():
    with pytest.raises(ValueError, match="not a .csv file"):
        check_upload("statement.xlsx", b"Date,Amount\n")


def test_renamed_binary_rejected():
    fake_exe = b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xff\xff"  # start of a Windows .exe
    with pytest.raises(ValueError, match="binary data"):
        check_upload("program.csv", fake_exe)


def test_empty_file_rejected():
    with pytest.raises(ValueError, match="empty"):
        check_upload("empty.csv", b"  \n")


# --- AC4: amounts to integer sen --------------------------------------------------


@pytest.mark.parametrize(
    "text, sen",
    [
        ("1,234.50", 123450),  # thousands separator
        ("RM 12.5", 1250),  # currency prefix, one decimal
        ("rm12.50", 1250),
        ("MYR 7", 700),
        ("-45.00", -4500),  # negative
        ("(45.00)", -4500),  # accounting brackets = negative
        ("RM (45.00)", -4500),
        ("-RM45.00", -4500),
        ("+5,800.00", 580000),
        ("0.005", 1),  # rounds half up
        ("0.004", 0),
        ("10.125", 1013),
        ("99,999,999.99", 9_999_999_999),  # largest allowed
        ("-99999999.99", -9_999_999_999),
    ],
)
def test_parse_amount(text, sen):
    assert parse_amount(text) == sen


@pytest.mark.parametrize(
    "text, reason",
    [
        ("abc", "non-numeric amount"),
        ("12.3.4", "non-numeric amount"),
        ("1,23.00", "non-numeric amount"),  # misplaced comma
        ("", "missing amount"),
        ("RM", "missing amount"),
        ("100,000,000.00", "amount out of range"),
        ("-100000000.00", "amount out of range"),
    ],
)
def test_parse_amount_rejects(text, reason):
    with pytest.raises(ValueError, match=reason):
        parse_amount(text)


# --- AC4: day-first dates ---------------------------------------------------------


@pytest.mark.parametrize(
    "text, iso",
    [
        ("03/04/2026", "2026-04-03"),  # ambiguous: read day-first, 3 April
        ("31/12/2026", "2026-12-31"),
        ("2026-04-03", "2026-04-03"),
        ("03-Apr-2026", "2026-04-03"),
        (" 05/11/2026 ", "2026-11-05"),
    ],
)
def test_parse_date(text, iso):
    assert parse_date(text) == iso


@pytest.mark.parametrize("text", ["31/02/2026", "2026/11/04", "12/31/2026", "", "yesterday"])
def test_parse_date_rejects(text):
    with pytest.raises(ValueError, match="bad date"):
        parse_date(text)


# --- AC31: masking ----------------------------------------------------------------


def test_mask_card_number_example_from_requirements():
    assert mask_long_numbers("CARD 4111111111111111 PAYMENT") == "CARD ************1111 PAYMENT"


def test_mask_12_digit_account_number():
    assert mask_long_numbers("IBG 123456789012") == "IBG ********9012"


def test_mask_spaced_card_number_keeps_spaces():
    assert mask_long_numbers("4111 1111 1111 1111") == "**** **** **** 1111"


def test_short_numbers_not_masked():
    text = "REF 12345678901 ON 04/12/2026"  # 11 digits: below the 12-digit rule
    assert mask_long_numbers(text) == text
