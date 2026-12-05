"""Smoke tests of the screens with Streamlit's AppTest, in demo mode (sample data)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from expenses import db, demo
from expenses.ocr import find_tesseract

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def tesseract_installed() -> bool:
    try:
        find_tesseract()
        return True
    except ValueError:
        return False


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "1")
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert not at.exception
    return at


def go_to(at: AppTest, page: str) -> AppTest:
    at.sidebar.radio[0].set_value(page)
    at.run()
    assert not at.exception, at.exception
    return at


def all_text(at: AppTest) -> str:
    parts = [e.value for kind in ("markdown", "caption", "info", "warning", "error", "success")
             for e in getattr(at, kind)]
    parts += [m.label + " " + str(m.value) for m in at.metric]
    return "\n".join(str(p) for p in parts)


@pytest.mark.parametrize("page", ["Upload", "Transactions", "Dashboard", "Budgets", "About"])
def test_every_page_renders_in_demo_mode(app, page):
    go_to(app, page)
    expected = "Upload a statement" if page == "Upload" else page
    assert app.header[0].value == expected


def test_upload_page_shows_sample_notice(app):  # AC32
    go_to(app, "Upload")
    assert "Use sample files only" in all_text(app)


def test_import_a_sample_file_from_the_upload_page(app):  # AC2, AC3, AC5
    go_to(app, "Upload")
    app.selectbox[0].set_value("bad_rows.csv").run()
    app.button[0].click().run()
    assert not app.exception
    text = all_text(app)
    assert "6 rows saved, 7 rejected" in text
    assert len(app.dataframe) >= 2  # rejected rows and the import log


def test_demo_sample_month_explains_why_every_row_is_a_duplicate(app):  # AC18, UAT
    go_to(app, "Upload")
    app.selectbox[0].set_value("statement_bank_a_2026_11.csv").run()
    app.button[0].click().run()
    assert not app.exception
    assert "already in the demo history, so every row matches" in all_text(app)
    log = app.dataframe[-1].value
    assert log["file_name"].tolist()[-1] == demo.DEMO_LOG_NAME  # oldest row: loaded at start


def test_remove_all_duplicates_needs_a_tick(app):  # AC18, bulk removal
    go_to(app, "Upload")
    app.selectbox[0].set_value("statement_bank_a_2026_11.csv").run()
    app.button[0].click().run()  # every row of this month is a possible duplicate in the demo
    go_to(app, "Transactions")
    remove_all = next(b for b in app.button if b.label.startswith("Remove all"))
    assert remove_all.disabled
    next(c for c in app.checkbox if c.label.startswith("I have checked them")).check().run()
    next(b for b in app.button if b.label.startswith("Remove all")).click().run()
    assert not app.exception
    assert any(s.value == "Removed 177 possible duplicate rows." for s in app.success)
    assert not any(b.label.startswith("Remove all") for b in app.button)  # none left


def test_dashboard_shows_figures_and_forecast(app):  # AC27, AC22
    go_to(app, "Dashboard")
    labels = [m.label for m in app.metric]
    assert "Total spend (filtered period)" in labels and "Top category (excl. Other)" in labels
    assert any("Next month" in m.value or "Not enough data" in m.value for m in app.markdown)
    # The demo has rows in "Other", so the first action is to review them.
    assert any("need review" in w.value for w in app.warning)


def test_budget_page_shows_over_budget_message(app):  # AC21
    go_to(app, "Budgets")
    assert any(e.value.startswith("Over budget by RM") for e in app.error)


def test_budget_form_rejects_zero(app):  # AC20
    go_to(app, "Budgets")
    app.text_input[0].set_value("0")
    app.button[0].click().run()
    assert any("more than RM 0.00" in e.value for e in app.error)


def test_delete_all_needs_the_typed_word(app):  # AC30
    go_to(app, "Transactions")
    delete = next(b for b in app.button if b.label == "Delete all my data")
    assert delete.disabled
    app.text_input[0].set_value("DELETE").run()
    next(b for b in app.button if b.label == "Delete all my data").click().run()
    assert not app.exception
    assert "No data yet, load the sample or import a CSV." in all_text(app)


# --- Receipts (AC8-AC10) ---

needs_tesseract = pytest.mark.skipif(not tesseract_installed(), reason="Tesseract not installed")


def read_sample_receipt(at: AppTest, name: str = "r01_kedai_runcit.png") -> AppTest:
    go_to(at, "Upload")
    at.selectbox(key="receipt_sample").set_value(name).run()
    next(b for b in at.button if b.label == "Read receipt").click().run()
    assert not at.exception, at.exception
    return at


def receipt_rows(at: AppTest) -> list:
    return db.fetch_transactions(at.session_state.conn)


@needs_tesseract
def test_sample_receipt_prefills_the_form(app):
    read_sample_receipt(app)
    fields = {t.label: t.value for t in app.text_input}
    assert fields["Merchant"] == "KEDAI RUNCIT SRI MURNI"
    assert fields["Total (RM)"] == "44.79"
    assert str(app.date_input[0].value) == "2026-11-03"


@needs_tesseract
def test_cancel_saves_nothing_and_forgets_the_draft(app):
    before = len(receipt_rows(app))
    read_sample_receipt(app)
    next(b for b in app.button if b.label == "Cancel").click().run()
    assert not app.exception
    assert len(receipt_rows(app)) == before
    assert "receipt_draft" not in app.session_state
    assert "Nothing was saved" in all_text(app)


@needs_tesseract
def test_confirm_saves_one_receipt_row(app):
    before = len(receipt_rows(app))
    read_sample_receipt(app)
    next(b for b in app.button if b.label == "Confirm and save").click().run()
    assert not app.exception
    rows = receipt_rows(app)
    assert len(rows) == before + 1
    saved = [r for r in rows if r["source"] == "receipt"]
    assert len(saved) == 1 and saved[0]["amount_sen"] == -4479
    assert "receipt_draft" not in app.session_state
    assert "Saved spending of RM 44.79" in all_text(app)
    assert "-RM 44.79 in the Transactions table" in all_text(app)


@needs_tesseract
def test_confirm_with_a_blank_total_shows_an_error_and_saves_nothing(app):
    before = len(receipt_rows(app))
    read_sample_receipt(app, "r06_kopitiam_slip.png")  # no total on this receipt
    assert next(t for t in app.text_input if t.label == "Total (RM)").value == ""
    next(b for b in app.button if b.label == "Confirm and save").click().run()
    assert any("Please enter the total" in e.value for e in app.error)
    assert len(receipt_rows(app)) == before


def test_upload_page_offers_sample_receipts(app):
    go_to(app, "Upload")
    assert "r01_kedai_runcit.png" in app.selectbox(key="receipt_sample").options
