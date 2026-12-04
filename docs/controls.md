# Controls

Status: issues #1 (CSV import), #2 (categorise, corrections, duplicates), #5 (model) and #7
(receipt reading, logic part). Later issues add
export escaping, delete-all screen, privacy notice.

## Input checks: uploaded CSV (AC1, AC6)

Done in `validate.check_upload` and `importers.read_csv` / `apply_mapping`, before anything is
saved. Each failure raises `ImportProblem` with a plain-language message; nothing is written,
not even a log row.

| Check | Rule | Message (example) |
|---|---|---|
| Extension | must be `.csv` (any case) | `'statement.xlsx' is not a .csv file. Please upload a CSV statement.` |
| Size | at most 5 MB (5,242,880 bytes) | `The file is 6.0 MB. The limit is 5 MB.` |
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
| Size | 5 MB or less, same limit as CSV (`validate.MAX_FILE_BYTES`) | `The file is 6.2 MB. The limit is 5 MB.` |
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

| Reason | When |
|---|---|
| `wrong number of columns` | row has more or fewer cells than the header |
| `bad date` | not a real date in `DD/MM/YYYY`, `YYYY-MM-DD` or `DD-Mon-YYYY` (e.g. 31/02/2026) |
| `empty description` | description blank after trimming |
| `missing amount` | amount (or both debit and credit) blank |
| `non-numeric amount` | not a number after removing `RM`/`MYR`, spaces, brackets and sign; commas must be thousands separators |
| `amount out of range` | more than RM 99,999,999.99 either way |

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
- `db.delete_all` empties transactions, budgets, import log and user rules (screen in issue #3).
