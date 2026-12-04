"""Smoke tests of the screens with Streamlit's AppTest, in demo mode (sample data)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")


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


def test_dashboard_shows_figures_and_forecast(app):  # AC27, AC22
    go_to(app, "Dashboard")
    labels = [m.label for m in app.metric]
    assert "Total spend (filtered period)" in labels and "Top category (excl. Other)" in labels
    assert any("Next month" in m.value or "Not enough data" in m.value for m in app.markdown)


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
