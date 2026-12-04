# Design

Status: issues #1 (CSV import, database, sample data), #2 (categorise, corrections,
duplicates), #5 (forecast, unusual spend, categorisation model) and #7 (receipt reading, logic
part). Later issues extend this page.

## Architecture

```mermaid
flowchart LR
  subgraph scripts
    G[make_sample_data.py] --> S[(data/sample/*.csv)]
  end
  subgraph src/expenses
    V[validate.py<br/>file checks, amount, date, masking]
    I[importers.py<br/>read CSV, guess mapping, check rows]
    D[db.py<br/>all SQL, parameterised]
  end
  U[Uploaded CSV bytes] --> I
  S --> I
  I --> V
  I -->|categorise hook| C[categorise.py<br/>user rule, keyword rule, model, Other]
  I --> P[duplicates.py<br/>flag same date + amount + merchant]
  C --> D
  P --> D
  I --> D
  D --> DB[(SQLite<br/>sql/schema.sql)]
  D --> R[sql/reports.sql]
```

The screens (`app.py`, issue #3) will call `importers.import_csv` and `db` functions only;
no SQL or parsing lives in screen code.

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
| `categorise` callback in `import_csv`, defaulting to `categorise.categorise_transaction` | Every imported row gets a category (AC12) without the screen having to remember; tests can pass their own function or None. |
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
