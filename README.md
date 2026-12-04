# Receipt & Expense Tracker

Turn a bank statement CSV or a receipt into categorised spending, budget warnings and a
clean export, and correct anything the tool guessed wrong.

**Demo:** <https://receipt-expense-tracker-demo.streamlit.app>. Sample data is already loaded.
**Use the sample files only**, never a real statement: the demo runs on a public server. It
goes to sleep after 12 hours without visitors; if you see a "wake up" button, click it and
wait about a minute. Changes last only for your browser session.

![Dashboard: total spend, change from last month, top category and monthly trend](docs/screenshots/dashboard.jpg)

## The problem

People do not know where their money goes. Bank statements are hard to read and typing every
line into a spreadsheet is soon abandoned. This app reads the statement you already have (or
a receipt photo), sorts it into categories, and shows how much you spend, on what and at
whom, month by month, against a budget. Currency is Malaysian ringgit (MYR).

## Features

- **Import a statement CSV** (5 MB at most). Column names are guessed (English and Malay
  headers, one amount column or debit/credit) and can be changed. Every bad row is listed
  with its row number and reason; none is dropped silently. A 177-row month is imported and
  categorised in about 0.1 s (target under 60 s, AC7).
- **Add a receipt** (photo or PDF, 5 MB at most): merchant, date and total are read (PDF text,
  or Tesseract OCR) and pre-filled for you to check; nothing is saved until you confirm, and
  the file is never kept. On the made-up sample receipts: date and total right on **16/16
  clear** receipts, **0/3 blurred**; 0.35 s per receipt on average
  ([methodology](docs/methodology.md#receipt-reading-ac11)).
- **Card and account numbers masked** to the last 4 digits before anything is saved.
- **Categories:** your own corrections first, then 90 built-in keyword rules, then a small
  machine-learning model (TF-IDF + logistic regression), else "Other" marked for review.
  Correct a category in the table and the same merchant is categorised that way next time.
  Honest result on merchants the tool has never seen: **27.5% right with rules alone, 33.9%
  with the model**, against a target of 85%
  ([methodology](docs/methodology.md#model-ac15), [limitations](docs/limitations.md)).
  So expect to correct many rows on your first import; each correction teaches the tool.
- **Possible duplicates** flagged (same date, amount, merchant), never deleted for you; a
  warning before importing the same file twice.
- **Dashboard:** total spend, change from last month, top category (excluding Other), monthly
  trend, category breakdown, top 5 merchants (values on every bar, plus tables), next-month
  forecast with a range, unusual spending with the reason in words.
- **Budgets:** monthly limit per category, spent / left / percent in words, "Over budget by
  RM x.xx".
- **Export** the filtered rows as CSV with every field, safe to open in a spreadsheet
  (formula escaping).
- **Your data stays yours:** runs locally on one SQLite file, no network calls (tested), and
  "Delete all my data".
- **Power BI report** on the same sample data, with matching totals (see below).

## Quick start

You need **Python 3.12** and git. Tesseract is optional: it is only needed to read receipt
photos and scanned PDFs. Without it everything else works, and the OCR tests are skipped.

**Windows (PowerShell)**

```
git clone https://github.com/InazNazifa/receipt-expense-tracker.git
cd receipt-expense-tracker
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt      # app + pytest and ruff; requirements.txt = app only
streamlit run app.py                     # demo mode: sample data, nothing saved
```

**macOS / Linux**

```
git clone https://github.com/InazNazifa/receipt-expense-tracker.git
cd receipt-expense-tracker
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
streamlit run app.py
```

The app opens at <http://localhost:8501>.

**Tesseract (optional, for receipt photos):** installation guide at
<https://tesseract-ocr.github.io/tessdoc/Installation.html>. Windows: the installer from
UB Mannheim (linked there), default folder `C:\Program Files\Tesseract-OCR` is found
automatically; elsewhere set `TESSERACT_CMD`. macOS: `brew install tesseract`. Ubuntu/Debian:
`sudo apt install tesseract-ocr`.

**Keep your own data between runs** (local mode, saved in `data/private/expenses.db`,
git-ignored):

```
$env:DEMO_MODE = "0"; streamlit run app.py       # Windows PowerShell
DEMO_MODE=0 streamlit run app.py                 # macOS / Linux
```

**Tests and style check:**

```
python -m pytest -q
ruff check .
```

More detail: [docs/deployment.md](docs/deployment.md).

## Power BI report

`powerbi/ExpenseTracker.pbix` (and the reviewable Power BI Project `ExpenseTracker.pbip`) shows
the same sample history as a star schema with DAX measures (Total Spend, Previous Month,
Month-on-Month %, Budget, Variance, 3-Month Average) on three pages: Overview, Category detail,
Budget vs actual. Total Spend per month equals the app's figures (RM 62,735.55 over six
months; checked in Desktop and by a test). How to refresh, the model and the measures:
[powerbi/README.md](powerbi/README.md).

![Power BI Overview page](powerbi/screenshots/01-overview.jpg)

## Limitations

In short (full list in [docs/limitations.md](docs/limitations.md)):

- Categorisation of unseen merchants is far below target (33.9% vs 85%), measured on made-up
  data only; many rows go to "needs review".
- Receipts: printed only, no handwriting; blurred photos fail (0/3). Always check the form.
- MYR only; dates are read day-first (`03/04/2026` is 3 April). Not tested on real bank exports.
- Refunds are not subtracted from spend or budgets.
- The forecast needs 3 full months and is a rough guide, not financial advice.
- Single user, no accounts. The hosted demo is public and resets: use the sample files only.

## Documents

| Document | What it answers |
|---|---|
| [User guide](docs/user-guide.md) | How to use each page, with screenshots |
| [Requirements](docs/requirements.md) | Users, stories, the 34 acceptance criteria, success measures |
| [Design](docs/design.md) | Architecture, data flow, decisions and why |
| [Data dictionary](docs/data-dictionary.md) | Every table and column |
| [Methodology](docs/methodology.md) | Rules, model, forecast, unusual spend, OCR: how measured and results |
| [Controls](docs/controls.md) | Input checks, errors, privacy, security, responsible AI |
| [Testing](docs/testing.md) | How to run, latest results, AC-to-test evidence |
| [UAT](docs/uat.md) | User acceptance scenarios and sign-off |
| [Deployment](docs/deployment.md) | Local setup, hosting, secrets, rollback |
| [Maintenance](docs/maintenance.md) | Routine tasks, common faults, handover |
| [Limitations](docs/limitations.md) | What it cannot do, known issues, next ideas |
| [Power BI](powerbi/README.md) | Report model, measures, refresh |
| [Changelog](CHANGELOG.md) | Versions |

## How it was built

Python 3.12, pandas, scikit-learn, SQLite (queries in `sql/`), Streamlit and Plotly,
pdfplumber and Tesseract, Power BI Desktop, pytest and ruff in GitHub Actions.

**AI assistance:** this project was built with AI coding assistants. The author reviewed and
tested every part and can explain how it works. All sample data is made up
([data/sample/README.md](data/sample/README.md)).

## Licence

MIT, see [LICENSE](LICENSE).
