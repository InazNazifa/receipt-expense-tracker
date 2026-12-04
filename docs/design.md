# Design

Status: v1.0.0, all features built: issues #1 (CSV import, database, sample data), #2
(categorise, corrections, duplicates), #3 + #4 (the Streamlit app), #5 (forecast, unusual
spend, categorisation model), #6 (Power BI report), #7 (receipt reading and confirm form) and
#8 (documentation).

## Architecture

```mermaid
flowchart LR
  subgraph scripts
    G[make_sample_data.py<br/>make_sample_receipts.py] --> S[(data/sample)]
    TR[train.py] --> MF[(models/categoriser.joblib)]
  end
  subgraph src/expenses
    V[validate.py<br/>file checks, amount, date, masking]
    I[importers.py<br/>read CSV, guess mapping, check rows,<br/>save confirmed receipt]
    O[ocr.py + parser.py<br/>receipt text, merchant/date/total]
    C[categorise.py<br/>user rule, keyword rule, model, Other]
    M[model.py<br/>TF-IDF + logistic regression]
    P[duplicates.py<br/>flag same date + amount + merchant]
    D[db.py<br/>all SQL, parameterised]
  end
  U[Uploaded CSV] --> I
  RC[Uploaded receipt] --> O -->|after the user confirms| I
  S --> I
  I --> V
  I --> C
  MF --> M --> C
  I --> P
  C --> D
  P --> D
  I --> D
  D --> DB[(SQLite<br/>sql/schema.sql)]
  D --> R[sql/reports.sql]
```

## Modules

| Module | Job | Screen code? |
|---|---|---|
| `app.py` | Streamlit pages, widgets, messages; calls the modules below | yes, only here |
| `validate.py` | File checks, amount and date parsing, card-number masking | no |
| `importers.py` | CSV reading, column guessing, row checks, import; `save_confirmed_receipt`; `categorise_with_model` (the default categoriser) | no |
| `categorise.py` | Category order (user rule, keyword rule, model, Other), corrections into user rules | no |
| `model.py` | Train, threshold, save and load the categorisation model | no |
| `duplicates.py` | Duplicate flags, keep/remove, earlier import of the same file | no |
| `ocr.py` | Receipt upload checks, PDF text layer, image clean-up, Tesseract | no |
| `parser.py` | Merchant, date and total from receipt text | no |
| `reports.py` | Load, filter, dashboard figures, chart tables, flags in words | no |
| `forecast.py` | Next-month forecast (baseline, SES) | no |
| `unusual.py` | Unusual spend flag (median/MAD, Other skipped) | no |
| `budgets.py` | Budget limits and status text | no |
| `export.py` | CSV export with formula escaping | no |
| `demo.py` | Demo or local database; loads the sample in demo mode | no |
| `db.py` | Every SQL statement, through placeholders | no |

## Screens (issues #3, #4, #7)

```mermaid
flowchart LR
  APP[app.py<br/>screens only] --> DM[demo.py<br/>demo or local database]
  APP --> IM[importers.py]
  APP --> RP[reports.py<br/>load, filter, figures, table]
  APP --> EX[export.py<br/>CSV + formula escaping]
  APP --> BU[budgets.py<br/>limits, status]
  APP --> CA[categorise.correct_category]
  APP --> DU[duplicates.py keep/remove]
  RP --> UN[unusual.py]
  APP --> FC[forecast.py]
  DM --> IM
  RP --> D[db.py]
  BU --> D
  BU --> RS[sql/reports.sql<br/>spend_by_category]
```

`app.py` draws the pages and calls `src/expenses`; it holds no SQL, parsing or sums. Each run
loads every transaction once (`reports.load_transactions`, which also adds the unusual flag),
then the sidebar filters make one filtered DataFrame that the table, the dashboard and the
export all use (AC29).

| Page | What it shows | Calls |
|---|---|---|
| Upload | "Use sample files only" notice (demo); sample file or own CSV (5 MB); masked preview of the first 10 lines; five column selectboxes pre-filled by `guess_mapping`; "already imported" warning with a confirm box (AC19); Import; result with rejected rows (masked); import log. Below it, **Upload a receipt** (issue #7): sample receipt or own jpg/png/pdf, Read receipt, then a form pre-filled with merchant, date, total (blank where not found) and the read text in an expander; Confirm and save / Cancel. Only the parsed draft is kept in `session_state`; after Confirm or Cancel it is deleted and the uploader gets a new key, so the bytes are dropped too (AC10) | `read_upload`, `guess_mapping`, `find_previous_import`, `import_csv`, `db.fetch_import_log`; `ocr.extract_text`, `parser.parse_receipt`, `importers.save_confirmed_receipt` |
| Transactions | Filtered table with flags in words (possible duplicate, needs review, unusual: reason); category column editable; CSV export of the rows shown; keep/remove for flagged duplicates; "Delete all my data" after typing DELETE | `reports.transactions_table`, `correct_category`, `export.to_csv_bytes`, `keep_duplicate`, `remove_duplicate`, `db.delete_all` |
| Dashboard | Total spend for the filtered period; latest month vs the month before (RM and %); top category (excluding Other, unless nothing else has spend); monthly trend, category breakdown and top 5 merchants as one-colour bars with the RM value on every bar plus a "Show as a table" expander; forecast sentence; unusual rows | `reports.summarise`, `monthly_trend`, `category_breakdown`, `top_merchants`, `forecast_from_transactions`, `forecast_text` |
| Budgets | Month picker; form to set a limit in RM per category; per budget a progress bar with "Spent RM x of RM y, RM z left (n% used)" and an "Over budget by RM x.xx" error when strictly over | `budgets.parse_limit_rm`, `set_budget`, `budget_status` |
| About | What it does, privacy notice, limitations, AI-assistance note | none |

## Power BI report (issue #6, AC34)

`scripts/export_powerbi.py` turns `data/sample/transactions.csv` into four star-schema CSVs in
`powerbi/data/` (fact Transactions with positive spend only; Category, Merchant, Budgets). The
Power BI Project `powerbi/ExpenseTracker.pbip` reads them through Power Query and adds a Date
table and the DAX measures. Model diagram, measures and pages: `powerbi/README.md`.

```mermaid
flowchart LR
  T[(data/sample/transactions.csv)] --> X[scripts/export_powerbi.py] --> C[(powerbi/data/*.csv)]
  C --> PQ[Power Query: trim, types, Date table] --> M[Model + DAX measures] --> R[3 report pages]
```

## Data flow: importing a statement

```mermaid
flowchart TD
  A[file name + bytes] --> B{check_upload<br/>.csv? 5 MB or less? text, no NUL bytes?}
  B -- no --> X[ImportProblem message<br/>nothing saved, no log row]
  B -- yes --> C[read_csv<br/>header + rows with line numbers]
  C -- empty / header only --> X
  C --> M[guess_mapping<br/>or the user's mapping]
  M -- no date / description / amount column --> X
  M --> R[for each row:<br/>column count, parse_date, mask + description, parse_amount]
  R -- one reason per bad row --> J[rejected rows]
  R --> T[Transaction objects<br/>amount in sen]
  T --> K[categorise: user rule, then keyword rule,<br/>then model, else Other + needs_review]
  K --> Q[flag duplicates against saved rows<br/>and earlier rows in the file]
  Q --> W[one DB transaction:<br/>insert rows + import_log]
  J --> W
```

## Data flow: reading a receipt (issue #7)

```mermaid
flowchart TD
  A[file name + bytes] --> B{ocr.check_receipt_upload<br/>type, 5 MB, magic bytes, decodes?}
  B -- no --> X[ValueError message<br/>nothing saved]
  B -- PDF with text layer --> T[pdfplumber text]
  B -- image or scanned PDF --> O[clean_image in memory<br/>grayscale, enlarge, sharpen, autocontrast] --> Q[Tesseract --psm 4]
  T --> P[parser.parse_receipt<br/>ReceiptDraft: merchant, date, total, raw text]
  Q --> P
  P --> F[confirm form in app.py<br/>user checks and edits]
  F -- Cancel --> N[nothing saved, bytes dropped]
  F -- Confirm --> S[importers.save_confirmed_receipt<br/>validate, mask, categorise, flag duplicates]
  S --> D[(transactions, source = receipt)]
```

Modules follow the plan: `ocr.py` (file checks, PDF text, image clean-up, Tesseract) and
`parser.py` (regular expressions for total, date, merchant; no I/O, so it is tested with plain
strings). Saving lives in `importers.py` next to `import_csv` because it reuses the same
categorise and duplicate steps.

API for the screen:

| Call | Returns / raises |
|---|---|
| `ocr.extract_text(file_name, data)` | the receipt's text; `ValueError` with a user message for a bad file or missing Tesseract |
| `parser.parse_receipt(text)` | `ReceiptDraft(merchant, txn_date, total_sen, raw_text)`, any field may be `None` |
| `importers.save_confirmed_receipt(conn, merchant, txn_date, total_sen)` | the saved `db.Transaction`; `ValueError` with a user message for a bad form value |

## Decisions

| Decision | Why |
|---|---|
| Money as integer sen; parse with `Decimal`, round half up | Floats cannot hold 0.10 exactly; sums of floats drift. Integers add exactly. |
| Python `csv` module for reading, not `pandas.read_csv` | We need each row's line number and to reject a row with the wrong number of columns individually. pandas either fails the whole file or skips such rows, which would break "no row dropped silently" (AC3). pandas is used later for analysis. |
| Blank lines are skipped and not counted as data rows | They carry no data; counting them as rejected would confuse users. |
| Row number = line number in the file, header is line 1 | Matches what the user sees when opening the file in a text editor or Excel. |
| One reason per rejected row, checked in order: column count, date, description, amount | AC3 asks for one reason; a fixed order makes the result predictable. |
| Header guessing: exact name match first, then "contains" match; a column is used once | Exact first stops `Value Date` being taken as an amount column. Malay headers included. |
| If both an amount and debit/credit columns are guessed, use the amount column | Files with one signed amount column do not also have debit/credit columns. The user can change it. |
| Debit/credit amount = credit minus debit, empty treated as zero | Some banks write `0.00` in the unused column. |
| Masking runs before the row becomes a Transaction | Nothing unmasked ever reaches the database (AC31). Separators in `4111 1111 ...` are kept. |
| Merchant = cleaned description for CSV rows | Statements have no merchant column. Issue #2 matches rules against this text. |
| `categorise` callback in `import_csv`, defaulting to `importers.categorise_with_model` (rules, then the model) | Every imported row gets a category (AC12) without the screen having to remember; tests can pass their own function or None. |
| Rule decision is a pure function (`choose_category`) separate from the database | The importer and `scripts/evaluate_rules.py` use the same code, so the AC14 figure measures what the app does. |
| Built-in keywords stored as `merchant_rules` rows (created_by `seed`) inserted by `sql/schema.sql` | One source of truth, visible as data; `INSERT OR IGNORE` keeps re-running the schema safe; `delete_all` keeps them. |
| Rules match whole words, longest pattern first | Stops `rest` matching `interest` and `pasar` matching `pasaraya`; a specific phrase beats a single word. |
| A saved user rule gives source `user`, confidence 1.0 | It is the user's own decision carried forward; `rule` means the built-in list. See methodology. |
| User rule pattern = merchant without a trailing `REF123456` | The reference changes on every line; without stripping it a correction would never match again. |
| `model` argument between keyword rules and Other | The model (AC15) plugs in without changing the order; user rules and keywords always win over it. |
| Model (AC15): TF-IDF char_wb 2-5 n-grams + logistic regression in one sklearn `Pipeline`, saved with joblib to `models/categoriser.joblib` and committed | Small (about 450 KB), no extra dependency, the app works without a training step. One `Pipeline` object means the vectoriser and classifier can never get out of step. |
| Model threshold 0.30 = lowest candidate whose merchant-grouped 5-fold CV guesses are right at least 50% of the time; chosen on training merchants only | The hold-out stays a fair test; "right more often than wrong" is a simple, explainable bar for answering instead of asking the user. Details and numbers: `docs/methodology.md`. |
| Default import step `importers.categorise_with_model` (rules, then `model.load_model()`), loaded once and cached | Measured better than rules alone on hold-out merchants (33.9% vs 27.5%), so it is the default (AC15); if the file is missing it is rules only. `categorise_transaction` alone stays available for rules-only. |
| `scripts/evaluate_model.py` reuses `evaluate()` from `scripts/evaluate_rules.py` and `choose_category` | (a), (b), (c) are scored by the same code and the same decision function the app runs. |
| Duplicates flagged in `import_csv` before insert, never deleted | AC18: the user decides; earlier rows in the same file count too. |
| Only flagged rows can be removed by `remove_duplicate` | A wrong id from the screen can never delete an ordinary transaction. |
| Re-imported file detected by content hash, decision left to the screen | AC19 asks the user first; `find_previous_import` gives the screen the earlier import to name. |
| Whole import is one database transaction | Either every good row and the log row are saved, or none. |
| File-level rejections write no `import_log` row | AC1 says "nothing is saved". |
| All tables created up front, `CREATE TABLE IF NOT EXISTS` | Later issues do not need migrations; running the schema twice is safe. Added `needs_review` (AC13) and `import_log.file_hash` (AC19) to the plan's model for this reason. |
| Named queries in `sql/reports.sql`, loaded by `db.read_query` | SQL stays in `.sql` files (shared standard) and is tested. |
| Sample data from a seeded script, committed | Anyone can regenerate it and a test proves the committed files match. |
| Forecast (issue #5): baseline = mean of last 3 full months, range = their min-max; SES only with 12+ months and only if it wins on 6 held-back months (rolling one-step MAE) | Min-max needs no assumption on 3 points and is what the user really spent; SES is a few lines, so no statsmodels. Details: `docs/methodology.md`. |
| Forecast takes `today` as a parameter | The current partial month is excluded; tests fix the date. |
| Unusual spend (issue #5): robust z = 0.6745 x (x - median) / MAD > 3.5 against earlier rows of the same category, 10+ entries; MAD = 0 falls back to 3x median | Median and MAD are not dragged by the outliers they are looking for; earlier rows only, so a flag never changes later. |
| `forecast.py` and `unusual.py` take a pandas DataFrame, not a DB connection | Pure functions, easy to test; the screen reads the rows and passes them in. |
| Receipt fields not found are `None`, never guessed | A blank field is easy to spot on the form; a wrong guess may be confirmed without noticing. |
| Total = largest amount on a TOTAL/GRAND TOTAL/JUMLAH line, after removing subtotal, cash and change lines | Total after tax or rounding is always at least the total before it; simpler than ordering rules. |
| Receipt date reuses `validate.parse_date` after rewriting the match to `DD/MM/YYYY` | One date checker for statements and receipts; impossible dates are rejected the same way. |
| OCR clean-up is grayscale, enlarge, sharpen, autocontrast; no fixed threshold | Tesseract already thresholds internally (Otsu), so a fixed threshold was not added; clear samples score 100% without it. Revisit if real photos need it. |
| Receipt saved through `save_confirmed_receipt` with the form's values, not the draft | The user's corrections are what gets saved; the parser's guess is only a pre-fill (AC10). |
| Receipt stored as spending (negative `amount_sen`), `file_hash` empty | Receipts are purchases; no file is kept, so there is nothing to hash against (AC10). |
| Sample receipts drawn with Pillow's built-in font | Same letters on Windows and the Ubuntu CI, no font file in the repo. |
| Pages chosen with a sidebar radio, not `st.navigation` | Simplest to read, and `AppTest` can switch pages by setting the radio. |
| Filters in the sidebar, applied once by `reports.filter_transactions` | One filter function, one filtered DataFrame for table, dashboard and export, so they cannot disagree (AC29). Budgets ignore the filters: a budget is for a whole month and category. |
| Unusual flags computed on the full history, before filtering | A flag depends on earlier rows; filtering first would change flags with the date range. |
| "Other" is never checked for unusual spend | It is the catch-all for unrecognised merchants, so it has no usual amount. Before this rule the demo flagged 56 rows, all in Other, all noise (`docs/methodology.md`). |
| Top category leaves out "Other" (falls back to it only when no other category has spend) | Other is the catch-all for unrecognised merchants; with many rows still in review it was the "top category" in the demo, which tells the user nothing they can act on. |
| Dashboard change = latest month in the rows shown vs the calendar month before it, also from the rows shown | Keeps every figure inside the same filter. If that month is outside the filter, the page says there is no previous month instead of guessing. |
| Category correction in `st.data_editor`, keyed by a hash of the rows shown | Only the category column is editable. A new key whenever the rows change means an old edit can never be applied to a different row after a filter change or a correction. |
| Delete-all needs the typed word DELETE | A second click is easy to make by accident; a typed word is not (AC30). |
| Demo mode = in-memory SQLite per browser session; default when neither `DEMO_MODE` nor `EXPENSES_DB_PATH` is set | Visitor edits stay in the session, a new session starts from the sample, and a hosted copy with no settings never writes a visitor's data to disk (AC32). Locally, set `EXPENSES_DB_PATH` or `DEMO_MODE=0`. |
| Demo data imported through the normal importer and categoriser, not inserted with the true labels | The demo then shows what the app really does, including rows left as Other for review that a visitor can correct. Inserting the generator's labels would make the categories look better than they are (hold-out accuracy 27.5% rules only, 33.9% with the model; AC14, AC15). |
| `db.connect` uses `check_same_thread=False` | Streamlit reruns a session's script on different threads, one run at a time; the session keeps one connection. |
| Export: UTF-8 with byte-order mark, `amount_rm` from `Decimal` | Excel shows Malay text correctly; the RM text reads back to exactly the same sen (AC25). |
| `.streamlit/config.toml`: `maxUploadSize = 5`, `gatherUsageStats = false` | The uploader refuses big files before they reach Python (the importer checks again); no usage statistics leave the computer. |
| Power BI reads exported CSVs, not the SQLite database | Desktop needs no ODBC driver; the CSVs are a fixed, reviewable snapshot; the same file feeds the app demo, so totals can be tested in Python. |
| Fact table holds spend only (debits, as positive RM); credits left out | Same rule as the app's spend totals (assumption 7), so `SUM` is Total Spend and equals the app per month (tested). |
| Budgets as their own table (category x month), joined to Date on the 1st of the month | Budgets have a coarser grain than transactions; joining both tables only through Date and Category keeps one filter path to each (no ambiguity). |
| Date table built in Power Query (not DAX `CALENDAR`) | Same tool as the other tables' steps; its range follows the data on refresh. |
| Power BI Project (TMDL + PBIR) committed, `.pbix` saved from it | Text files can be reviewed in a pull request; the `.pbix` is the easy-to-open copy. |
| Made-up budgets fixed in the export script (`MONTHLY_BUDGET_RM`) | One source; the app's budget demo can load `powerbi/data/budgets.csv`. |
