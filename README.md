# Receipt & Expense Tracker

Turn a bank statement CSV into categorised spending, budget warnings and a clean export,
and correct anything the tool guessed wrong.

**Demo:** `DEMO_URL_TBD` (sample data only; it may take a minute to wake up)

`[Screenshot: Dashboard]`

## The problem

People do not know where their money goes. Bank statements are hard to read and typing every
line into a spreadsheet is soon abandoned. This app reads the statement you already have,
sorts it into categories, and shows how much you spend, on what and at whom, month by month.
Currency is Malaysian ringgit (MYR).

## Features

- **Import a statement CSV** (5 MB at most). Column names are guessed (English and Malay
  headers, one amount column or debit/credit) and can be changed. Every bad row is listed
  with its row number and reason; none is dropped silently.
- **Add a receipt** (photo or PDF, 5 MB at most): merchant, date and total are read (PDF text,
  or Tesseract OCR) and pre-filled for you to check; nothing is saved until you confirm, and
  the file is never kept. On the made-up samples: date and total right on 16/16 clear
  receipts, 0/3 blurred ([methodology](docs/methodology.md)).
- **Card and account numbers masked** to the last 4 digits before anything is saved.
- **Categories** from your own corrections first, then built-in keyword rules, else "Other"
  marked for review. Correct a category in the table and the same merchant is categorised
  that way next time.
- **Possible duplicates** flagged (same date, amount, merchant), never deleted for you; a
  warning before importing the same file twice.
- **Dashboard:** total spend, change from last month, top category, monthly trend, category
  breakdown, top 5 merchants (values on every bar, plus tables), next-month forecast with a
  range, unusual spending with the reason.
- **Budgets:** monthly limit per category, spent / left / percent in words, "Over budget by
  RM x.xx".
- **Export** the filtered rows as CSV with every field, safe to open in a spreadsheet
  (formula escaping).
- **Your data stays yours:** runs locally on one SQLite file, no network calls (tested), and
  "Delete all my data".

## Quick start

```
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py              # demo mode: sample data, nothing saved
```

To keep your own data between runs, start in local mode: `DEMO_MODE=0 streamlit run app.py`
(PowerShell: `$env:DEMO_MODE = "0"; streamlit run app.py`). Details in
[docs/deployment.md](docs/deployment.md).

Tests: `pip install -r requirements-dev.txt`, then `python -m pytest -q` and `ruff check .`.

## Limitations

- MYR only; dates are read day-first (`03/04/2026` is 3 April).
- Receipts: printed only, no handwriting. Reading was measured on program-drawn sample
  receipts; real photos will be read less well, so always check the form before confirming.
  Photos need Tesseract installed (see [docs/deployment.md](docs/deployment.md)).
- Keyword rules recognise only about 1 in 4 merchants they have never seen (27.5% on the
  hold-out set, target 85% missed), so many rows land in "Other" for review. All training
  and test data is made up.
- Refunds are not subtracted from spend or budgets.
- The forecast needs 3 full months and is a rough guide, not financial advice.
- The hosted demo is public: use the sample files only. Its data lasts for your browser
  session.

## Documents

[User guide](docs/user-guide.md) ·
[Requirements](docs/requirements.md) ·
[Design](docs/design.md) ·
[Data dictionary](docs/data-dictionary.md) ·
[Methodology](docs/methodology.md) ·
[Controls](docs/controls.md) ·
[Testing](docs/testing.md) ·
[Deployment](docs/deployment.md) ·
[Changelog](CHANGELOG.md)

## How it was built

Python 3.12, pandas, SQLite (queries in `sql/`), Streamlit and Plotly, pytest and ruff in
GitHub Actions. Built with help from an AI coding assistant; every part was reviewed and
tested by the author, who can explain how it works. Sample data is made up
(`data/sample/README.md`).

## Licence

MIT, see [LICENSE](LICENSE).
