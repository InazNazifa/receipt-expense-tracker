"""Receipt upload checks, text extraction, parser rules and saving after confirmation
(AC8-AC11)."""

import csv
import importlib.util
import io
from pathlib import Path

import pytest
from PIL import Image

from expenses import db
from expenses.importers import save_confirmed_receipt
from expenses.ocr import check_receipt_upload, extract_text, find_tesseract
from expenses.parser import parse_receipt

ROOT = Path(__file__).resolve().parents[1]
RECEIPTS = ROOT / "data" / "sample" / "receipts"


def load_generator():
    spec = importlib.util.spec_from_file_location(
        "make_sample_receipts", ROOT / "scripts" / "make_sample_receipts.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def png_bytes() -> bytes:
    out = io.BytesIO()
    Image.new("L", (40, 20), 255).save(out, format="PNG")
    return out.getvalue()


def tesseract_installed() -> bool:
    try:
        find_tesseract()
        return True
    except ValueError:
        return False


# --- Parser rules (AC9) ---

def test_total_ignores_subtotal_tax_cash_and_change():
    draft = parse_receipt("KEDAI ABC\nSUBTOTAL 42.25\nSST 6% 2.54\nTOTAL RM 44.79\n"
                          "CASH 50.00\nCHANGE 5.21")
    assert draft.total_sen == 4479


def test_jumlah_is_the_total_and_jumlah_kecil_tunai_baki_are_not():
    draft = parse_receipt("RESTORAN XYZ\nJUMLAH KECIL 20.10\nJUMLAH RM 20.10\n"
                          "TUNAI 50.00\nBAKI 29.90")
    assert draft.total_sen == 2010


def test_grand_total_after_rounding_wins_over_sub_total():
    draft = parse_receipt("SHOP\nSUB TOTAL 140.00\nSST 6% 8.40\nROUNDING -0.02\n"
                          "GRAND TOTAL RM 148.38")
    assert draft.total_sen == 14838


def test_total_amount_on_the_next_line_is_found():
    assert parse_receipt("SHOP\nTOTAL\nRM 12.50").total_sen == 1250


def test_no_total_word_gives_none():
    draft = parse_receipt("KOPITIAM\nKopi O 2.20\nRoti bakar 3.50\nDate: 12/11/2026")
    assert draft.total_sen is None


def test_total_items_count_is_not_money():
    assert parse_receipt("SHOP\nTOTAL ITEMS: 3").total_sen is None


def test_first_of_two_dates_is_used():
    draft = parse_receipt("SHOP\nDate: 11/11/2026\nReturn by 25/11/2026")
    assert draft.txn_date == "2026-11-11"


@pytest.mark.parametrize("text, expected", [
    ("05/11/2026", "2026-11-05"),  # day first, not 11 May
    ("05.11.2026", "2026-11-05"),
    ("05-11-26", "2026-11-05"),
    ("09/11/26 08:14", "2026-11-09"),
    ("2026-11-14 16:20", "2026-11-14"),
    ("07-Nov-2026", "2026-11-07"),
    ("07 NOV 2026", "2026-11-07"),
])
def test_date_formats(text, expected):
    assert parse_receipt(f"SHOP\nDate: {text}").txn_date == expected


def test_impossible_date_is_skipped_for_the_next_valid_one():
    assert parse_receipt("SHOP\n31/02/2026\n01/03/2026").txn_date == "2026-03-01"


def test_merchant_skips_headers_and_mostly_digit_lines():
    draft = parse_receipt("TAX INVOICE\n123-456 #\n****\nFARMASI SIHAT\nLot 3 Jalan Kenanga")
    assert draft.merchant == "FARMASI SIHAT"


def test_nothing_found_gives_all_none_and_keeps_raw_text():
    draft = parse_receipt("~~ 12 ##\n")
    assert (draft.merchant, draft.txn_date, draft.total_sen) == (None, None, None)
    assert draft.raw_text == "~~ 12 ##\n"


# --- Upload checks (AC8) ---

def test_png_and_pdf_are_accepted():
    assert check_receipt_upload("r.PNG", png_bytes()) == "image"
    pdf = (RECEIPTS / "r14_kedai_cermin_mata.pdf").read_bytes()
    assert check_receipt_upload("r.pdf", pdf) == "pdf"


@pytest.mark.parametrize("name, data, message", [
    ("receipt.gif", b"GIF89a", "not a .jpg, .png or .pdf"),
    ("receipt.png", b"", "empty"),
    ("receipt.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * (5 * 1024 * 1024), "over the 5 MB limit"),
    ("receipt.png", b"MZ\x90\x00 a renamed program", "not really a .png"),
    ("receipt.jpg", png_bytes(), "not really a .jpg"),
    # Cut inside the pixel data: 8-byte signature + 25-byte IHDR + 8-byte IDAT header = 41.
    ("receipt.png", png_bytes()[:45], "could not be read"),  # cut-off image
    ("receipt.pdf", b"%PDF-1.4\nnot really a pdf", "could not be read"),
])
def test_bad_uploads_give_a_message(name, data, message):
    with pytest.raises(ValueError, match=message):
        check_receipt_upload(name, data)


def test_extract_text_checks_the_upload_first():
    with pytest.raises(ValueError, match="not really"):
        extract_text("receipt.png", b"MZ\x90\x00")


# --- Text extraction (AC8) ---

def test_pdf_text_layer_is_read_without_ocr(monkeypatch):
    def no_ocr(image):
        raise AssertionError("OCR must not run for a PDF with a text layer")

    monkeypatch.setattr("expenses.ocr.ocr_image", no_ocr)
    lines = [("KEDAI CONTOH", ""), ("Date: 20/11/2026", ""), ("SUBTOTAL", "40.00"),
             ("TOTAL", "RM 42.40")]
    pdf = load_generator().text_pdf(lines)
    draft = parse_receipt(extract_text("receipt.pdf", pdf))
    assert (draft.merchant, draft.txn_date, draft.total_sen) == (
        "KEDAI CONTOH", "2026-11-20", 4240)


@pytest.mark.skipif(not tesseract_installed(), reason="Tesseract OCR is not installed")
def test_ocr_reads_a_clear_sample_receipt():
    data = (RECEIPTS / "r01_kedai_runcit.png").read_bytes()
    draft = parse_receipt(extract_text("r01_kedai_runcit.png", data))
    assert draft.merchant == "KEDAI RUNCIT SRI MURNI"
    assert draft.txn_date == "2026-11-03"
    assert draft.total_sen == 4479


def test_extract_text_writes_nothing_to_disk(monkeypatch, tmp_path):
    """AC10: reading a receipt leaves no file behind (checked in the working folder)."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("expenses.ocr.ocr_image", lambda image: "")
    extract_text("receipt.png", png_bytes())
    extract_text("receipt.pdf", (RECEIPTS / "r14_kedai_cermin_mata.pdf").read_bytes())
    assert list(tmp_path.iterdir()) == []


def test_sample_labels_cover_the_required_cases():
    with open(RECEIPTS / "labels.csv", encoding="utf-8") as f:
        labels = list(csv.DictReader(f))
    assert all((RECEIPTS / row["file"]).is_file() for row in labels)
    cases = " ".join(row["case"] for row in labels)
    for case in ("subtotal vs total", "no total", "two dates", "JUMLAH", "blurred"):
        assert case in cases
    assert sum(p.stat().st_size for p in RECEIPTS.iterdir()) < 2 * 1024 * 1024


# --- Saving only after confirmation (AC10) ---

def test_confirmed_receipt_is_saved_as_receipt_spending():
    conn = db.connect(":memory:")
    txn = save_confirmed_receipt(conn, "Farmasi Sihat", "2026-11-07", 4707)
    rows = db.fetch_transactions(conn)
    assert len(rows) == 1
    row = rows[0]
    assert (row["source"], row["txn_date"], row["merchant"], row["amount_sen"]) == (
        "receipt", "2026-11-07", "Farmasi Sihat", -4707)
    assert row["category_id"] == txn.category_id is not None


def test_reading_and_parsing_alone_save_nothing(monkeypatch):
    conn = db.connect(":memory:")
    monkeypatch.setattr("expenses.ocr.ocr_image", lambda image: "SHOP\nTOTAL 9.90")
    parse_receipt(extract_text("receipt.png", png_bytes()))
    assert db.fetch_transactions(conn) == []


def test_saved_receipt_masks_card_numbers_and_flags_a_duplicate():
    conn = db.connect(":memory:")
    save_confirmed_receipt(conn, "Shop 4111 1111 1111 1111", "2026-11-07", 990)
    second = save_confirmed_receipt(conn, "shop  4111 1111 1111 1111", "2026-11-07", 990)
    rows = db.fetch_transactions(conn)
    assert rows[0]["merchant"] == "Shop **** **** **** 1111"
    assert second.is_duplicate_flag and rows[1]["is_duplicate_flag"] == 1


@pytest.mark.parametrize("merchant, date, total, message", [
    ("", "2026-11-07", 100, "merchant"),
    ("Shop", "", 100, "date"),
    ("Shop", "07/13/2026", 100, "not valid"),
    ("Shop", "2026-11-07", None, "total"),
    ("Shop", "2026-11-07", 0, "more than RM 0.00"),
    ("Shop", "2026-11-07", -500, "more than RM 0.00"),
])
def test_bad_confirm_form_values_give_a_message_and_save_nothing(merchant, date, total, message):
    conn = db.connect(":memory:")
    with pytest.raises(ValueError, match=message):
        save_confirmed_receipt(conn, merchant, date, total)
    assert db.fetch_transactions(conn) == []
