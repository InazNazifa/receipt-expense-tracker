"""Receipt & Expense Tracker: the Streamlit screens.

Screen code only. Parsing, SQL, filtering, figures, export and budgets live in
src/expenses, where they are unit-tested without Streamlit.
Run: streamlit run app.py
"""

import hashlib
import os
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))  # `import expenses` uninstalled

from expenses import budgets, db, demo, export, reports
from expenses.categorise import correct_category
from expenses.duplicates import (
    find_previous_import,
    keep_duplicate,
    remove_all_duplicates,
    remove_duplicate,
)
from expenses.forecast import forecast_from_transactions
from expenses.importers import (
    ColumnMapping,
    ImportProblem,
    file_hash,
    guess_mapping,
    import_csv,
    read_upload,
    save_confirmed_receipt,
)
from expenses.ocr import extract_text
from expenses.parser import parse_receipt
from expenses.validate import mask_long_numbers, parse_amount

PAGES = ["Upload", "Transactions", "Dashboard", "Budgets", "About"]
SAMPLE_FILES = ["statement_bank_a_2026_11.csv", "statement_bank_b_2026_10.csv",
                "statement_bank_c_2026_09.csv", "bad_rows.csv"]
RECEIPT_DIR = demo.SAMPLE_DIR / "receipts"
SAMPLE_RECEIPTS = sorted(p.name for p in RECEIPT_DIR.iterdir()
                         if p.suffix in (".png", ".jpg", ".pdf"))
NO_DATA = "No data yet, load the sample or import a CSV."
NO_MATCH = "No transactions match the filters."
NONE = "(none)"

st.set_page_config(page_title="Receipt & Expense Tracker", layout="wide")


def connection():
    """One database per browser session: in memory with the sample in demo mode, else the file."""
    if "conn" not in st.session_state:
        st.session_state.conn, st.session_state.demo = demo.open_database(os.environ)
    return st.session_state.conn


def sidebar_filters(df: pd.DataFrame) -> pd.DataFrame:
    """Date and category filters shared by Transactions, Dashboard and export (AC29)."""
    if df.empty:
        return df
    st.sidebar.subheader("Filters")
    st.sidebar.caption("Apply to Transactions, Dashboard and the export.")
    first, last = date.fromisoformat(df["txn_date"].min()), date.fromisoformat(df["txn_date"].max())
    picked = st.sidebar.date_input("Date range", value=(first, last), min_value=first,
                                   max_value=last)
    start, end = (picked[0], picked[-1]) if picked else (None, None)  # one date while picking
    categories = st.sidebar.multiselect("Categories (empty = all)", sorted(df["category"].unique()))
    return reports.filter_transactions(df, start, end, categories)


def bar_chart(table: pd.DataFrame, category_column: str, alt: str, horizontal: bool = False):
    """One-colour bar chart with the RM value written on every bar (AC28, NFR3)."""
    if horizontal:
        fig = px.bar(table, x="spend_rm", y=category_column, text="label", orientation="h")
        fig.update_yaxes(autorange="reversed", title=None)
        fig.update_xaxes(title="Spend (RM)")
    else:
        fig = px.bar(table, x=category_column, y="spend_rm", text="label")
        fig.update_yaxes(title="Spend (RM)")
        fig.update_xaxes(title=None, type="category")
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_layout(margin={"t": 10, "b": 10}, height=320)
    st.plotly_chart(fig, alt=alt)


def money_table(table: pd.DataFrame, columns: dict[str, str]) -> None:
    """The figures behind a chart as a table, for readers who do not use the chart."""
    with st.expander("Show as a table"):
        st.dataframe(table[list(columns)].rename(columns=columns), hide_index=True)


# ---------------------------------------------------------------- Upload

def page_upload(conn) -> None:
    upload_statement(conn)
    upload_receipt(conn)


def upload_statement(conn) -> None:
    st.header("Upload a statement")
    if st.session_state.demo:
        st.warning("Use sample files only. This demo runs on a public server, so do not upload "
                   "a real bank statement. Your changes last only for this browser session.")

    source = st.radio("File", ["Use a sample file", "Upload my own CSV"], horizontal=True)
    if source == "Use a sample file":
        name = st.selectbox("Sample file", SAMPLE_FILES)
        data = (demo.SAMPLE_DIR / name).read_bytes()
    else:
        uploaded = st.file_uploader("Statement CSV (5 MB at most)", type=["csv"])
        if uploaded is None:
            show_import_log(conn)
            return
        name, data = uploaded.name, uploaded.getvalue()

    try:
        header, _rows = read_upload(name, data)
    except ImportProblem as problem:
        st.error(str(problem))
        show_import_log(conn)
        return

    fh = file_hash(data)
    st.subheader("Preview (first 10 rows)")
    lines = data.decode("utf-8-sig", errors="replace").splitlines()[:11]
    st.code("\n".join(mask_long_numbers(line) for line in lines), language=None)

    st.subheader("Columns")
    st.caption("Guessed from the header names. Change them if they are wrong. Use either one "
               "amount column, or debit and credit columns.")
    mapping = column_mapping(header, fh)

    previous = find_previous_import(conn, fh)
    confirmed = True
    if previous is not None:  # AC19
        st.warning(f"This file was already imported as '{previous['file_name']}' on "
                   f"{previous['imported_at']} UTC ({previous['rows_ok']} rows). Importing it "
                   "again adds every row a second time, flagged as possible duplicates.")
        confirmed = st.checkbox("Import it again anyway", key=f"again-{fh}")

    if st.button("Import", type="primary", disabled=not confirmed):
        try:
            result = import_csv(conn, name, data, mapping)
        except ImportProblem as problem:
            st.error(str(problem))
        else:
            st.session_state.last_import = result
            st.rerun()

    show_last_import()
    show_import_log(conn)


def upload_receipt(conn) -> None:
    """Read a receipt, pre-fill a form, save only on Confirm (AC8-AC10). Only the parsed
    draft is kept between reruns, never the file; after Confirm or Cancel the uploader gets
    a new key, so Streamlit drops the uploaded bytes too."""
    st.header("Upload a receipt")
    st.caption("A photo (.jpg, .png) or PDF of a printed receipt, 5 MB at most. The merchant, "
               "date and total are read for you to check; nothing is saved until you confirm.")
    if message := st.session_state.pop("receipt_message", None):
        st.success(message)
    if "receipt_draft" not in st.session_state:
        choose_receipt()
    else:
        confirm_receipt(conn, st.session_state.receipt_draft)


def choose_receipt() -> None:
    source = st.radio("Receipt", ["Use a sample receipt", "Upload my own receipt"],
                      horizontal=True, key="receipt_source")
    if source == "Use a sample receipt":
        name = st.selectbox("Sample receipt", SAMPLE_RECEIPTS, key="receipt_sample")
        data = (RECEIPT_DIR / name).read_bytes()
    else:
        uploaded = st.file_uploader("Receipt photo or PDF", type=["jpg", "jpeg", "png", "pdf"],
                                    key=f"receipt_upload_{st.session_state.get('receipt_n', 0)}")
        if uploaded is None:
            return
        name, data = uploaded.name, uploaded.getvalue()
    if st.button("Read receipt"):
        try:
            with st.spinner("Reading the receipt..."):
                st.session_state.receipt_draft = parse_receipt(extract_text(name, data))
        except ValueError as problem:
            st.error(str(problem))
        else:
            st.rerun()


def confirm_receipt(conn, draft) -> None:
    st.subheader("Check and confirm")
    st.caption("Fill in anything left blank and correct anything read wrongly.")
    with st.form("receipt_form"):
        merchant = st.text_input("Merchant", value=draft.merchant or "")
        txn_date = st.date_input("Date", value=date.fromisoformat(draft.txn_date)
                                 if draft.txn_date else None, format="DD/MM/YYYY")
        total = st.text_input("Total (RM)", value=f"{draft.total_sen / 100:.2f}"
                              if draft.total_sen is not None else "")
        confirm = st.form_submit_button("Confirm and save", type="primary")
        cancel = st.form_submit_button("Cancel")
    with st.expander("Text read from the receipt"):
        st.code(mask_long_numbers(draft.raw_text) or "(no text found)", language=None)

    if cancel:
        finish_receipt("Cancelled. Nothing was saved.")
    elif confirm:
        try:
            total_sen = parse_amount(total) if total.strip() else None
        except ValueError:
            st.error("The total is not a number. Enter it like 12.50.")
            return
        try:
            txn = save_confirmed_receipt(conn, merchant, txn_date, total_sen)
        except ValueError as problem:
            st.error(str(problem))
            return
        names = {i: name for name, i in db.category_ids(conn).items()}
        # Receipts are spending: say so, because the table shows the amount as negative.
        message = (f"Saved spending of {reports.format_rm(-txn.amount_sen)}: {txn.merchant}, "
                   f"{txn.txn_date}, category {names[txn.category_id]}. It shows as "
                   f"{reports.format_rm(txn.amount_sen)} in the Transactions table.")
        if txn.is_duplicate_flag:
            message += " Possible duplicate: check it on the Transactions page."
        finish_receipt(message)


def finish_receipt(message: str) -> None:
    """Forget the draft and reset the uploader (AC10), then show the message."""
    del st.session_state.receipt_draft
    st.session_state.receipt_n = st.session_state.get("receipt_n", 0) + 1
    st.session_state.receipt_message = message
    st.rerun()


def column_mapping(header: list[str], fh: str) -> ColumnMapping:
    """Five selectboxes pre-filled from guess_mapping (AC2). Keyed by file, so a new file
    starts from a fresh guess."""
    guess = guess_mapping(header)
    options = [NONE] + header
    labels = {"date": "Date", "description": "Description", "amount": "Amount (one column)",
              "debit": "Debit (money out)", "credit": "Credit (money in)"}
    chosen = {}
    for column, (field, label) in zip(st.columns(len(labels)), labels.items()):
        current = getattr(guess, field)
        index = options.index(current) if current else 0
        value = column.selectbox(label, options, index=index, key=f"map-{field}-{fh}")
        chosen[field] = None if value == NONE else value
    return ColumnMapping(**chosen)


def show_last_import() -> None:
    """Result of the latest import in this session: counts and every rejected row (AC3)."""
    result = st.session_state.get("last_import")
    if result is None:
        return
    st.success(f"Imported '{result.file_name}': {result.rows_ok} rows saved, "
               f"{result.rows_rejected} rejected, out of {result.data_rows} data rows.")
    flagged = sum(t.is_duplicate_flag for t in result.transactions)
    if flagged:
        message = (f"{flagged} rows are flagged as possible duplicates. Check them on the "
                   "Transactions page.")
        if st.session_state.demo and flagged == result.rows_ok:
            message += (" This month is already in the demo history, so every row matches "
                        "a row that was there before.")
        st.info(message)
    if result.rejected:
        st.subheader("Rejected rows")
        st.dataframe(pd.DataFrame({
            "row": [r.row_number for r in result.rejected],
            "reason": [r.reason for r in result.rejected],
            # Card or account numbers are masked before anything is shown (AC31).
            "row as in the file": [mask_long_numbers(",".join(r.raw)) for r in result.rejected],
        }), hide_index=True)


def show_import_log(conn) -> None:
    st.subheader("Import log")
    log = db.fetch_import_log(conn)
    if not log:
        st.caption("No imports yet.")
        return
    st.dataframe(pd.DataFrame(
        [dict(r) for r in log],
        columns=["imported_at", "file_name", "rows_ok", "rows_rejected", "reason_summary"],
    ), hide_index=True)


# ---------------------------------------------------------------- Transactions

def page_transactions(conn, all_rows: pd.DataFrame, shown: pd.DataFrame) -> None:
    st.header("Transactions")
    if all_rows.empty:
        st.info(NO_DATA)
    elif shown.empty:
        st.info(NO_MATCH)
    else:
        st.caption(f"{len(shown)} transactions. Change a category in the table to correct it; "
                   "the same merchant gets that category on later imports.")
        edit_categories(conn, shown)
        st.download_button("Export these rows as CSV", export.to_csv_bytes(shown),
                           file_name="transactions.csv", mime="text/csv")
        st.caption(f"The export has the same {len(shown)} rows as the table, with every field.")
        review_duplicates(conn, shown)
    delete_everything(conn)


def edit_categories(conn, shown: pd.DataFrame) -> None:
    """The table, with only the category editable (AC16)."""
    table = reports.transactions_table(shown)
    # A new key whenever the rows change, so an old edit is never applied to a different row.
    key = "table-" + hashlib.sha256(table.to_csv().encode()).hexdigest()[:16]
    edited = st.data_editor(
        table, key=key, hide_index=True,
        disabled=[c for c in table.columns if c != "category"],
        column_config={
            "category": st.column_config.SelectboxColumn(
                "category", options=list(db.category_ids(conn)), required=True),
            "confidence": st.column_config.NumberColumn(format="%.2f"),
        },
    )
    changes = reports.changed_categories(table, edited)
    for txn_id, category in changes:
        correct_category(conn, txn_id, category)
    if changes:
        st.rerun()


def review_duplicates(conn, shown: pd.DataFrame) -> None:
    """Keep or remove rows flagged as possible duplicates (AC18)."""
    if "duplicates_removed" in st.session_state:  # message from the bulk removal below
        st.success(st.session_state.pop("duplicates_removed"))
    flagged = shown[shown["is_duplicate_flag"] == 1]
    if flagged.empty:
        return
    st.subheader(f"Possible duplicates ({len(flagged)})")
    labels = {int(r.id): f"#{r.id}  {r.txn_date}  {r.merchant}  {reports.format_rm(r.amount_sen)}"
              for r in flagged.itertuples()}
    txn_id = st.selectbox("Flagged row", list(labels), format_func=labels.get)
    keep, remove = st.columns(2)
    if keep.button("Keep (it is genuine)"):
        keep_duplicate(conn, txn_id)
        st.rerun()
    if remove.button("Remove this row"):
        remove_duplicate(conn, txn_id)
        st.rerun()
    # Bulk removal deletes data, so it needs a tick first, like "Delete all my data".
    sure = st.checkbox(f"I have checked them: remove all {len(flagged)} possible duplicates")
    if st.button(f"Remove all {len(flagged)} possible duplicates", disabled=not sure):
        removed = remove_all_duplicates(conn, list(labels))
        st.session_state["duplicates_removed"] = f"Removed {removed} possible duplicate rows."
        st.rerun()


def delete_everything(conn) -> None:
    """Delete all my data, only after typing DELETE (AC30)."""
    with st.expander("Delete all my data"):
        st.write("Removes every transaction, budget, import log entry and your own category "
                 "rules. This cannot be undone.")
        typed = st.text_input("Type DELETE to confirm")
        if st.button("Delete all my data", disabled=typed != "DELETE"):
            db.delete_all(conn)
            st.session_state.pop("last_import", None)
            st.rerun()


# ---------------------------------------------------------------- Dashboard

def page_dashboard(all_rows: pd.DataFrame, shown: pd.DataFrame) -> None:
    st.header("Dashboard")
    if all_rows.empty:
        st.info(NO_DATA)
        return
    if shown.empty:
        st.info(NO_MATCH)
        return
    s = reports.summarise(shown)
    total, change, top = st.columns(3)
    total.metric("Total spend (filtered period)", reports.format_rm(s.total_spend_sen))
    if s.latest_month is None:
        change.metric("Latest month", "No spending")
    elif s.change_sen is None:
        change.metric(f"Spend in {s.latest_month}", reports.format_rm(s.latest_spend_sen))
        change.caption(f"No spending in {s.previous_month} in the rows shown, so no change.")
    else:
        pct = f" ({s.change_pct:+.1f}%)" if s.change_pct is not None else ""
        sign = "+" if s.change_sen > 0 else ""
        change.metric(f"Spend in {s.latest_month} vs {s.previous_month}",
                      reports.format_rm(s.latest_spend_sen),
                      delta=f"{sign}{reports.format_rm(s.change_sen)}{pct}",
                      delta_color="inverse")
    top.metric("Top category (excl. Other)", s.top_category or "None",
               reports.format_rm(s.top_category_spend_sen) if s.top_category else None,
               delta_color="off")
    review = int(shown["needs_review"].sum())
    if review:
        st.warning(f"{review} transactions need review (category \"Other\"). Categorise them on "
                   "the Transactions page first: the same merchants are then right on every "
                   "later import, and the figures below become more reliable.")

    st.subheader("Monthly trend")
    trend = reports.monthly_trend(shown)
    bar_chart(trend, "month", "Bar chart of spend per month")
    money_table(trend, {"month": "Month", "label": "Spend"})
    st.caption("Rising several months in a row? Review fixed costs (rent, bills, "
               "subscriptions), not just one month's treats.")

    left, right = st.columns(2)
    with left:
        st.subheader("By category")
        breakdown = reports.category_breakdown(shown)
        bar_chart(breakdown, "category", "Bar chart of spend per category", horizontal=True)
        money_table(breakdown, {"category": "Category", "label": "Spend", "share_pct": "Share %"})
    with right:
        st.subheader("Top 5 merchants")
        merchants = reports.top_merchants(shown)
        bar_chart(merchants, "merchant", "Bar chart of the top 5 merchants by spend",
                  horizontal=True)
        money_table(merchants, {"merchant": "Merchant", "label": "Spend",
                                "transactions": "Transactions"})
        st.caption("The first places to renegotiate, switch or cancel.")

    st.subheader("Next month forecast")
    st.write(reports.forecast_text(forecast_from_transactions(shown, date.today())))
    st.caption("Before committing to a new monthly cost, check it fits under the high end.")

    unusual = shown[shown["unusual"]]
    st.subheader(f"Unusual spending ({len(unusual)})")
    if unusual.empty:
        st.caption("Nothing unusual in the rows shown.")
    else:
        st.caption("Check each one: a mistake or a charge you don't recognise, dispute it with "
                   "the bank; a genuine one-off, ignore it.")
        st.dataframe(pd.DataFrame({"date": unusual["txn_date"], "merchant": unusual["merchant"],
                                   "reason": unusual["unusual_reason"]}), hide_index=True)


# ---------------------------------------------------------------- Budgets

def page_budgets(conn, all_rows: pd.DataFrame) -> None:
    st.header("Budgets")
    st.caption("A monthly limit per category. Uses all spending in the month; the sidebar "
               "filters do not apply here.")
    this_month = date.today().strftime("%Y-%m")
    months = sorted(set(all_rows["txn_date"].str[:7]) | {this_month}, reverse=True)
    latest = db.latest_month(conn) or this_month
    month = st.selectbox("Month", months, index=months.index(latest))

    with st.form("set_budget"):
        category_box, limit_box = st.columns(2)
        category = category_box.selectbox("Category", list(db.category_ids(conn)))
        limit_text = limit_box.text_input("Monthly limit (RM)", placeholder="e.g. 500")
        if st.form_submit_button("Save budget"):
            try:
                budgets.set_budget(conn, category, month, budgets.parse_limit_rm(limit_text))
            except ValueError as problem:
                st.error(str(problem))
            else:
                st.success(f"Saved: {category} {month}, limit RM {limit_text.strip()}.")

    statuses = budgets.budget_status(conn, month)
    if not statuses:
        st.info(f"No budgets for {month} yet.")
    for status in statuses:
        st.markdown(f"**{status.category}**")
        st.progress(min(status.percent_used, 100) / 100, text=status.text)
        if status.warning:  # AC21: in words, not only colour
            st.error(status.warning)


# ---------------------------------------------------------------- About

def page_about() -> None:
    st.header("About")
    st.markdown("""
**What it does.** Turns a bank statement CSV, or a receipt photo or PDF, into categorised
spending. It guesses the columns, rejects bad rows with a reason, reads a receipt's
merchant, date and total for you to confirm, gives each transaction a category (your own
rules first, then built-in keyword rules, then a small machine-learning model, else "Other"
for you to review), flags possible
duplicates and unusual amounts, tracks monthly budgets, forecasts next month's spend and
exports everything as CSV.

**Privacy.** Run locally, everything stays on your computer in one SQLite file
(`data/private/expenses.db` by default). The app sends nothing to outside services, and a
test checks that the code has no network calls. Card and account numbers (12 or more
digits) are masked to the last 4 digits before anything is saved. "Delete all my data" on
the Transactions page wipes it. The hosted demo runs on a public server: use the sample
files only. Its data lives in your browser session and is gone when the session ends.

**Limitations.**
- Malaysian ringgit (MYR) only; dates are read day-first.
- Receipts: printed receipts only (photo or PDF), no handwriting. Always check what was
  read before confirming: blurred photos are often read wrongly (see `docs/methodology.md`).
- Categories come from keyword rules and a small model, both tested on made-up data only.
  On merchants they had never seen, rules alone were right 27.5% of the time and rules plus
  the model 33.9% (see `docs/methodology.md`). Anything the tool is unsure about goes to
  "Other" marked "needs review", so check those rows.
- The forecast needs at least 3 full months and is a rough guide, not financial advice.
- Refunds are not subtracted from spend or budgets.

**How it was built.** Built with help from an AI coding assistant. Every part was reviewed
and tested, and the author can explain how each part works. Source, tests and documents
are in the repository.
""")


# ---------------------------------------------------------------- Main

conn = connection()
st.sidebar.title("Expense Tracker")
if st.session_state.demo:
    st.sidebar.info("Demo mode: sample data. Changes last for this browser session only.")
else:
    st.sidebar.caption(f"Local mode: data saved in {demo.local_db_path(os.environ)}")
page = st.sidebar.radio("Page", PAGES)
all_rows = reports.load_transactions(conn)
shown = sidebar_filters(all_rows)

if page == "Upload":
    page_upload(conn)
elif page == "Transactions":
    page_transactions(conn, all_rows, shown)
elif page == "Dashboard":
    page_dashboard(all_rows, shown)
elif page == "Budgets":
    page_budgets(conn, all_rows)
else:
    page_about()
