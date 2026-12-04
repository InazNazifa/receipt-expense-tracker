# Controls

Status: v1.0.0. Covers issues #1 (CSV import), #2 (categorise, corrections, duplicates),
#5 (model), #3 + #4 (the app: export escaping, delete-all, demo mode, budgets input, no
network calls) and #7 (receipt upload and confirm form), plus responsible-AI notes at the end.

## Input checks: uploaded CSV (AC1, AC6)

Done in `validate.check_upload` and `importers.read_csv` / `apply_mapping`, before anything is
saved. Each failure raises `ImportProblem` with a plain-language message; nothing is written,
not even a log row.

| Check | Rule | Message (example) |
|---|---|---|
| Extension | must be `.csv` (any case) | `'statement.xlsx' is not a .csv file. Please upload a CSV statement.` |
| Size | at most 5 MB (5,242,880 bytes) | `The file is over the 5 MB limit (6.00 MB).` Two decimals, so a file just over the limit does not read "5.0 MB" (`validate.too_big_message`). |
| Empty | no non-space bytes | `The file is empty.` |
| Binary content | any NUL byte means not text (catches a renamed `.exe`, image, zip) | `The file does not look like a text CSV (it contains binary data).` |
| Encoding | UTF-8 (byte-order mark removed), else Windows-1252 | `...(unreadable characters).` |
| Header only | header but no data rows | `The file has a header row but no data rows.` |
| Required columns | date, description, and amount or debit/credit | `Could not find a column for: date. Columns in the file: Description, Amount. Please choose them by hand.` |
| User mapping | every chosen column exists | `Column not in the file: Nope.` |

The file content is only ever read as text and split into cells; nothing in it is executed,
evaluated or used as SQL.

## Input checks: uploaded receipt (AC8, AC10)

Done in `ocr.check_receipt_upload`, which `ocr.extract_text` always calls first. Each failure
raises `ValueError` with a plain message; nothing is saved.

| Check | How | Message (example) |
|---|---|---|
| Type by name | suffix `.jpg`, `.jpeg`, `.png` or `.pdf` | `'x.gif' is not a .jpg, .png or .pdf file.` |
| Size | 5 MB or less, same limit and message as CSV (`validate.MAX_FILE_BYTES`, `too_big_message`) | `The file is over the 5 MB limit (6.20 MB).` |
| Empty | zero bytes | `The file is empty.` |
| Type by content (magic bytes) | PNG must start `89 50 4E 47 0D 0A 1A 0A`, JPG `FF D8 FF`, PDF `%PDF-`; a renamed program (`MZ...`) fails | `'x.png' is not really a .png file (its content does not match the name).` |
| Damaged file | Pillow decodes every pixel (`Image.load`); pdfplumber opens the PDF; any error means damaged. Pillow's decompression-bomb guard is left on. | `The image could not be read. It may be damaged.` |
| PDF pages | 1 to 5 pages, so the 10 s target holds | `The PDF has 12 pages. A receipt can have at most 5.` |
| Tesseract missing | `$TESSERACT_CMD`, then PATH, then the default Windows folder | `Receipt reading is not available ... You can still add the expense by hand.` |

**Nothing in an uploaded file is executed.** The bytes are only decoded as pixels (Pillow) or
parsed as a PDF (pdfplumber/pdfium, which do not run PDF JavaScript). Tesseract receives the
cleaned image, never the uploaded file. The parser treats the text as data and uses fixed
regular expressions.

**No image kept (AC10).** The file is handled as bytes in memory (`io.BytesIO`); no temporary
file is written (tested: `test_extract_text_writes_nothing_to_disk`), the bytes are not passed
to the database, and only the four confirmed values become a transaction.

**Saved only after confirmation (AC10, FR4).** `extract_text` and `parse_receipt` never touch
the database (tested). Only `importers.save_confirmed_receipt`, called when the user presses
Confirm, saves; it re-checks the form values (merchant not empty, valid date, total above
RM 0.00 and within the AC4 range), masks long digit runs (AC31), categorises and flags
duplicates like a statement row, and inserts one row with `source = 'receipt'` in one
transaction. Cancel = do not call it.

## Row checks (AC3, AC4)

Each data row gets exactly one outcome: saved, or rejected with its line number and one reason.
`rows_ok + rows_rejected` = number of non-blank data rows (tested).

Each rejected row has a short **kind** (counted in the import log's `reason_summary`, so
values do not split the groups) and a **detailed reason** shown beside the row on screen,
naming the bad value. Values in a reason pass through `mask_long_numbers` (AC31) and are cut
to 40 characters.

| Kind | When | Detailed reason (example) |
|---|---|---|
| `wrong number of columns` | row has more or fewer cells than the header | `wrong number of columns (expected 3, found 2)` |
| `bad date` | empty, or not a real date in `DD/MM/YYYY`, `YYYY-MM-DD` or `DD-Mon-YYYY` | `date '31/02/2026' is not a valid date (use DD/MM/YYYY, YYYY-MM-DD or DD-Mon-YYYY)`; `date is empty` |
| `empty description` | description blank after trimming | `description is empty` |
| `missing amount` | amount blank (also `()`, `-` or `RM` alone), or both debit and credit blank | `amount is empty`; `debit and credit are both empty` |
| `non-numeric amount` | not a number after removing `RM`/`MYR`, spaces, brackets and sign; commas must be thousands separators | `amount 'abc' is not a number`; `debit 'abc' is not a number` |
| `amount out of range` | more than RM 99,999,999.99 either way | `amount '-100,000,000.00' is more than RM 99,999,999.99` |

## Masking (AC31)

`validate.mask_long_numbers` replaces every digit except the last 4 in any run of 12 or more
digits (spaces or dashes between groups allowed) with `*`. It runs on the description before the
row is built, and the merchant is taken from the masked text, so a full card or account number
never reaches the database. Example: `CARD 4111111111111111 PAYMENT` becomes
`CARD ************1111 PAYMENT`. Runs of 11 digits or fewer (references, dates) are left alone.

## SQL safety

- All SQL is in `src/expenses/db.py` and `sql/*.sql`.
- Every value is passed with `?` or `:name` placeholders through `sqlite3`; no SQL string is
  built from user input. Test: a merchant named `X'); DROP TABLE transactions; --` is stored as
  plain text.
- `executescript` is used only for `sql/schema.sql`, a fixed file in the repository.
- The schema enforces allowed values with `CHECK` constraints (`source`, `category_source`,
  flags, `confidence` 0-1, `limit_sen > 0`) and foreign keys (`PRAGMA foreign_keys = ON`).

## Error handling

- File problems: `ImportProblem` (a `ValueError`) with a message for the screen; no crash.
- Row problems: collected as rejected rows; the import continues.
- The insert of rows plus the log row is one database transaction: an error saves nothing.

## Categorisation and corrections (issue #2)

| Control | How |
|---|---|
| Every row categorised | `import_csv` categorises by default; unmatched rows become Other with `needs_review = 1` (AC12, AC13) |
| Correction input checked | `correct_category` refuses a category not in the fixed list or an unknown transaction id with a `ValueError` message; nothing changes |
| Correction is atomic | the row update and the user rule are one database transaction |
| Rule text is data | patterns are matched with `re.escape`, so a merchant containing `.*` or `(` cannot act as a regular expression; stored with placeholders |
| Fair accuracy figure | keywords chosen from training merchants only; a test checks no keyword is a hold-out merchant name; the real figure is published (AC14, `docs/methodology.md`) |

## Categorisation model (AC15, issue #5)

| Control | How |
|---|---|
| Only the repo's own model file is loaded | `model.load_model()` reads the fixed path `models/categoriser.joblib`, committed with the code. joblib uses pickle, and unpickling can run code, so nothing user-supplied (uploads, URLs, paths from the screen) is ever passed to `joblib.load`. There is no screen to upload or replace a model. |
| Missing model file does not break imports | `load_model()` returns None and categorisation is rules only |
| Model cannot override the user or the rules | it runs only when no user rule and no keyword matched (AC13 order, tested) |
| Low-confidence guesses go to review | below the 0.30 threshold the model returns None: Other + `needs_review` |
| Fair evaluation | trained and threshold chosen on training merchants only (grouped CV); scored once on hold-out merchants; real numbers and caveats published in `docs/methodology.md` |
| Reproducible model | `scripts/train.py` is deterministic (fixed `random_state`); retraining steps in `docs/maintenance.md` |

## Duplicates (issue #2)

| Control | How |
|---|---|
| Nothing deleted automatically | possible duplicates are only flagged (AC18) |
| Removal limited to flagged rows | `remove_duplicate` deletes only where `is_duplicate_flag = 1`; any other id returns False |
| Re-import warning | `find_previous_import` returns the earlier import of the same file hash so the screen can ask first (AC19); if the user goes on, every repeated row is flagged |

## Privacy and data

- Sample data is made up by `scripts/make_sample_data.py` and `scripts/make_sample_receipts.py`
  (MIT); see `data/sample/README.md`.
- The database file (`*.db`) and `data/private/` are git-ignored.
- `db.delete_all` empties transactions, budgets, import log and user rules; the screen is
  below.

## Screens (issues #3, #4)

| Control | How | AC |
|---|---|---|
| Upload size | `.streamlit/config.toml` `maxUploadSize = 5` stops bigger files in the browser; `check_upload` checks again in Python | AC1 |
| Upload type | the uploader only offers `.csv`; `check_upload` still refuses other extensions and binary content | AC1 |
| Masked display | the file preview and the rejected-rows table pass every line through `mask_long_numbers`, so a card number in a rejected row is never shown in full | AC31 |
| Re-import | the same file hash shows a warning naming the earlier import; Import stays disabled until "Import it again anyway" is ticked | AC19 |
| Budget input | `parse_limit_rm` reuses `parse_amount`; zero, negative, empty or non-numeric gives "Please enter the limit as a number in RM..." or "The limit must be more than RM 0.00."; nothing saved; the schema's `CHECK (limit_sen > 0)` is the last line | AC20 |
| Category edit | only the category column of the table is editable, and only to one of the 10 categories (`SelectboxColumn`); `correct_category` checks again | AC16 |
| Duplicate removal | only rows with the flag can be removed (`remove_duplicate`) | AC18 |
| Delete all my data | the button is disabled until DELETE is typed; not typing it (cancel) changes nothing; categories and built-in rules stay because they are reference data | AC30 |

## Export (AC25, AC26)

- Every field of each row shown (after the same filters as the table), amounts in RM text
  and in sen.
- **Formula injection:** in `merchant` and `description`, a value starting with `=`, `+`, `-`,
  `@`, tab or carriage return gets a leading `'`, so Excel or Google Sheets shows it as text
  instead of running it. `=HYPERLINK("http://x","y")` is exported as
  `'=HYPERLINK("http://x","y")`. Amount columns are never changed (a negative amount still
  starts with `-`). Tab and carriage return go beyond AC26, following OWASP's CSV injection
  advice.
- The file is built in memory and handed to the browser; nothing is written on the server.

## Demo mode (AC32)

| Setting | Result |
|---|---|
| `DEMO_MODE=1` (or `true`, `yes`, `on`) | demo mode |
| `DEMO_MODE=0` (or `false`, `no`, `off`) | local mode |
| neither set, `EXPENSES_DB_PATH` empty | demo mode (safe default for a hosted copy) |
| `EXPENSES_DB_PATH` set | local mode, data in that file |

Demo mode opens a new in-memory SQLite database per browser session and loads the sample
history and four budgets. Uploads and edits stay in that session only and nothing is written
to disk; a new session starts again from the sample. The Upload page shows "Use sample files
only" and the sidebar says demo mode. Local mode keeps the data in the SQLite file
(`data/private/expenses.db` by default, git-ignored).

## No outbound network calls (AC33)

- `tests/test_no_network.py` reads every import in `app.py` and `src/` and fails if any
  networking module is imported (`socket`, `ssl`, `http`, `urllib`, `requests`, `httpx`,
  `aiohttp`, `smtplib` and others) or if `__import__` is called.
- `.streamlit/config.toml` sets `gatherUsageStats = false`, so Streamlit sends no usage
  statistics (also tested).
- Known limit: when started with `--server.headless true`, Streamlit itself looks up the
  computer's public IP to print an "External URL". A normal local start
  (`streamlit run app.py`) does not. This is Streamlit's code, not the app's; no user data is
  in that request.

## Responsible AI

The app uses two automated guessers: the categorisation model (TF-IDF + logistic
regression, AC15) and OCR on receipts (Tesseract, AC8-AC11). Neither makes a decision with
consequences on its own.

| Concern | Control |
|---|---|
| **Model limits are published, not hidden** | On merchants it has never seen the shipped pipeline is right 33.9% of the time (rules alone 27.5%, target 85% missed); the figures, confusion matrices and caveats (made-up data, hold-out seen while choosing settings) are in `docs/methodology.md`, the README and `docs/limitations.md`. The About page tells users to check rows marked "needs review". |
| **Low confidence goes to a person** | Below the 0.30 threshold the model gives no answer: the row is Other with the **needs review** flag, shown in words in the table. When the model answers, `category_source = model` and its confidence are stored and exported, so every guess can be traced. |
| **The user always wins** | The user's own rules and corrections come first and the model can never override them (AC13, tested); any category can be changed in the table (AC16). |
| **A human confirms every OCR result** | Receipt fields are only a pre-fill. Nothing is saved until the user presses Confirm and save; fields not found are left blank rather than guessed; the text read is shown so the user can check it (AC10, tested). Blurred receipts are known to fail (0/3), including one confident wrong value, and the user guide says so. |
| **Made-up training and test data** | The model is trained and measured only on made-up merchants from `scripts/make_sample_data.py`; no real person's data was used. This avoids privacy risk but means accuracy on real statements is unknown and probably lower; stated wherever the figures appear. |
| **No automated decisions with consequences** | The app never deletes a duplicate, never moves money, never saves a receipt or changes a category without the user, and sends nothing anywhere. Unusual-spend and duplicate flags, budgets and the forecast are prompts to look, labelled as a rough guide and "not financial advice". |
| **Bias and fairness** | The tool makes no decisions about people; the only harm from a wrong category is a wrong personal total, which the user can see and correct. Merchant names in Malay and English are both in the training data; other languages are not tested. |
| **Reproducible and reviewable** | Training is deterministic (`scripts/train.py`), the model file is committed, evaluation scripts are in the repo, and a test checks the published figures match the model. |
