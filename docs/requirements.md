# Requirements: Receipt & Expense Tracker

Status: draft for build. Written before any code. Author: AI persona (Finance / P2P process owner), not a real stakeholder.
Plan: `Portfolio Plan/01-receipt-expense-tracker.md`. Shared standards: `Portfolio Plan/00-portfolio-overview.md`.

## 1. Problem and users

People do not know where their money goes. Receipts get lost, bank statements are hard to read, and typing every line into a spreadsheet is soon abandoned. This tool turns a statement CSV (and, later, receipt photos or PDFs) into categorised spending, budget warnings and an exportable record, with the user always able to correct what the tool guessed.

**Users:** anyone with a bank statement export or paper/PDF receipts, working alone on their own data (no accounts, no sharing). Currency is MYR only.

**Priority tags.** The build window is about 1 day. Every AC is tagged:
- **core** = plan phases 0-3 (CSV import, categorise, corrections, duplicates, budgets, dashboard, export, controls). This is the smallest releasable version.
- **extra** = receipt OCR, ML model, forecast, unusual spend, Power BI. Built only if core is done and passing.

## 2. User stories and acceptance criteria

US9-US11 are added to the plan's US1-US8 so that every in-scope feature (dashboard, controls, Power BI) has a testable story. They do not widen the scope.

### US1. Upload a statement CSV (core)
**Accepted when** rows appear with date, description and amount, and bad rows are listed with the reason.

| ID | Tag | Acceptance criterion |
|---|---|---|
| AC1 | core | The uploader accepts `.csv` of at most 5 MB. A file over 5 MB, a file with another extension, or a file whose content is not text CSV (for example an `.exe` renamed `.csv`) is rejected with a plain-language message and nothing is saved. Test: oversize, wrong extension, renamed binary. |
| AC2 | core | The user can map CSV columns to date, description, and either one amount column or separate debit and credit columns. The mapping is pre-guessed from header names and can be changed before import. Test: three sample files with different headers import correctly. |
| AC3 | core | After import, valid rows are shown with date, description and amount. Every rejected row is listed with its row number and one reason (bad date, non-numeric amount, empty description, out-of-range amount). No row is dropped silently: rows_ok + rows_rejected equals the number of data rows in the file. |
| AC4 | core | Amounts are stored as integer sen (`1,234.50` becomes `123450`; `RM 12.5` becomes `1250`; `(45.00)` and `-45.00` are the same negative debit). Dates in `DD/MM/YYYY`, `YYYY-MM-DD` and `DD-Mon-YYYY` are all read day-first and stored as ISO dates. Test: rounding, thousands separators, negatives, mixed date formats, an amount of 99,999,999.99. |
| AC5 | core | Each import writes one `import_log` row: file name, time, rows_ok, rows_rejected, reason summary. The log is viewable in the app. |
| AC6 | core | An empty file, a header-only file, and a file missing a mappable date or amount column each give a clear message and no crash. |
| AC7 | core | The sample statement (one month, at least 150 rows) is imported and categorised in under 60 seconds on a normal laptop (target, to be confirmed by testing). |

### US2. Upload a receipt (extra)
**Accepted when** merchant, date and total are pre-filled for the user to confirm.

| ID | Tag | Acceptance criterion |
|---|---|---|
| AC8 | extra | The uploader accepts `.jpg`, `.png`, `.pdf` of at most 5 MB. A PDF with a text layer is read directly; images and scanned PDFs go through OCR. Wrong type, oversize or corrupt files give a message, not a crash. |
| AC9 | extra | Parser rules: total is the amount beside TOTAL or JUMLAH and ignores SUBTOTAL and CHANGE; date is the first valid date, read day-first; merchant is the first meaningful line. Anything not found is left blank. Test: subtotal vs total, no total, two dates, a blurred image. |
| AC10 | extra | The pre-filled form must be confirmed before anything is saved; cancelling saves nothing. After confirmation (or cancel) the uploaded image is not kept on disk or in the database. |
| AC11 | extra | On the made-up sample receipts, total and date are both correct on at least 80% of the clear ones, and one receipt is processed in under 10 seconds (targets, to be confirmed by testing). The measured result, including the blurred-image failures, is recorded in `docs/methodology.md`. |

### US3. Have expenses categorised (core, with an extra ML step)
**Accepted when** each expense has a category and a confidence.

| ID | Tag | Acceptance criterion |
|---|---|---|
| AC12 | core | Every saved transaction has a category from the fixed list (Food, Groceries, Transport, Utilities, Housing, Health, Shopping, Entertainment, Education, Other), a confidence from 0 to 1, and a category_source of rule, model or user. Test: no null category in the database after import. |
| AC13 | core | Categorisation order is: the user's own merchant rule, then built-in keyword rules; if neither matches, the category is "Other" with a review flag. Test: a user rule beats a keyword rule for the same merchant; an unknown merchant gets "Other" and is flagged for review. |
| AC14 | core | On a labelled test set of made-up transactions whose merchants do not appear in the rule list, rules-only categorisation is measured and its accuracy, per-category precision and recall are recorded. Target at least 85% accuracy (target, to be confirmed by testing; if missed, the real number is published and not hidden). |
| AC15 | extra | A TF-IDF character n-gram plus logistic regression model sits between keyword rules and "Other", with a confidence threshold. It is trained on about 1,000 made-up rows with varied spellings, tested on merchants not seen in training, and reported with accuracy, per-category precision and recall, and a confusion matrix, compared against rules alone. If the model does not beat rules, that is stated and rules stay as the default. |

### US4. Correct a category (core)
**Accepted when** the correction is saved and used for the same merchant next time.

| ID | Tag | Acceptance criterion |
|---|---|---|
| AC16 | core | The user can change a transaction's category in the Transactions table; the change persists after page reload, shows category_source = user and confidence 1.0. |
| AC17 | core | A correction creates a merchant rule (created_by = user). Re-importing a file, or importing a new row, with the same merchant gets that category, even when a built-in rule or the model disagrees. Test: correct one merchant, import a second file, assert the category. |

### US5. Be warned about duplicates (core)
**Accepted when** the same date, amount and merchant is flagged, not silently removed.

| ID | Tag | Acceptance criterion |
|---|---|---|
| AC18 | core | A new transaction with the same date, amount and merchant as an existing one is saved with the duplicate flag set and shown with a visible "possible duplicate" marker; nothing is deleted. The same amount and merchant on a different date is not flagged. The user can keep or remove a flagged row. |
| AC19 | core | Uploading a file whose content hash was already imported shows a warning naming the earlier import and asks for confirmation before importing again. |

### US6. Set a monthly budget (core)
**Accepted when** the user sees spent, remaining and over-budget warnings.

| ID | Tag | Acceptance criterion |
|---|---|---|
| AC20 | core | The user can set a limit in RM for a category and month (a positive amount, stored in sen; zero, negative or non-numeric input is rejected with a message). The Budgets page shows spent, remaining and percent used per category as text beside each progress bar. |
| AC21 | core | When spending in a category exceeds its limit, the row shows an "Over budget by RM x.xx" message in text (not colour only); at exactly the limit it does not warn. Test: set a budget, add transactions past it, assert the message. |

### US7. See likely next-month spend and unusual spend (extra)
**Accepted when** a forecast with a range is shown, or "not enough data".

| ID | Tag | Acceptance criterion |
|---|---|---|
| AC22 | extra | With fewer than 3 full months of data (test 0, 1, 2 months) the dashboard shows "not enough data" and no number. With 3 or more full months it shows the 3-month average as a baseline with a low-high range. |
| AC23 | extra | Exponential smoothing is offered only with 12 or more months, and is used only if its mean absolute error on held-back months beats the baseline; otherwise the baseline stays. The comparison is recorded in `docs/methodology.md`. Test with 3 and 24 months. |
| AC24 | extra | A transaction far above the usual for its category (using median and median absolute deviation, with at least 10 past entries in that category) is flagged as "unusual" with the reason in words. Categories with fewer than 10 entries are never flagged. |

### US8. Export my data (core)
**Accepted when** a CSV downloads with all fields.

| ID | Tag | Acceptance criterion |
|---|---|---|
| AC25 | core | The Export button downloads a CSV containing every transaction field (id, date, merchant, description, amount in RM and in sen, category, confidence, category_source, source, duplicate flag) and respects the current filters. Row count in the file equals the row count shown. Amounts round-trip to the same sen values when read back. |
| AC26 | core | In exported text fields (merchant, description), any value starting with `=`, `+`, `-` or `@` is escaped so a spreadsheet does not run it as a formula. Numeric amount columns are not altered. Test: a merchant named `=HYPERLINK("http://x","y")` is exported inert. |

### US9. See where my money goes (core)
**Accepted when** the dashboard answers "how much, vs last month, on what, at whom" in one screen.

| ID | Tag | Acceptance criterion |
|---|---|---|
| AC27 | core | The Dashboard shows: total spend for the selected period, change from the previous month in RM and percent, top category, and a clear "No data yet, load the sample or import a CSV" message when the database is empty. Figures equal an independent sum computed in a test. |
| AC28 | core | The Dashboard shows a monthly trend, a category breakdown and the top 5 merchants. Every chart carries data labels or a table so values are readable without relying on colour alone. |
| AC29 | core | Date-range and category filters apply to the Transactions table, the dashboard figures and the export, and the three always agree. An empty result shows "No transactions match", not an error. |

### US10. Stay in control of my data (core)
**Accepted when** I can wipe everything, sensitive numbers are masked, and the demo is clearly sample-only.

| ID | Tag | Acceptance criterion |
|---|---|---|
| AC30 | core | A "Delete all my data" button asks for confirmation (typed word or second click). After confirming, every table is empty; cancelling leaves data unchanged. |
| AC31 | core | Before saving, any run of 12 or more digits (card or account number) in description or merchant is masked, keeping only the last 4 digits. Test: `CARD 4111111111111111 PAYMENT` is saved as `CARD ************1111 PAYMENT`. |
| AC32 | core | In hosted demo mode the app loads the sample data at start, keeps visitor edits in the session only (a restart restores the sample), and shows the notice "Use sample files only" on the Upload page. Locally the data persists in the SQLite file. |
| AC33 | core | The About page states what the tool does, the privacy notice (local-only, nothing sent to outside services when run locally), and the limitations (MYR only, no handwriting, made-up training data). A test confirms the source code makes no outbound network calls. |

### US11. Open the data in Power BI (extra)
**Accepted when** the same sample numbers appear in a Power BI report.

| ID | Tag | Acceptance criterion |
|---|---|---|
| AC34 | extra | `powerbi/` contains a `.pbix` built from `data/sample/transactions.csv` (fact Transactions; dimensions Date, Category, Merchant), pages Overview, Category detail and Budget vs actual, the measures Total Spend, Previous Month, Month-on-Month %, Budget, Variance, 3-Month Average, screenshots, and a note explaining the model. Total Spend in Power BI equals the app's total for the same month. |

**Count: 34 ACs. Core: 25 (AC1-7, 12-14, 16-21, 25-33). Extra: 9 (AC8-11, 15, 22-24, 34).**

## 3. Non-functional requirements (mapped to ACs)

| Need | Where checked |
|---|---|
| Money stored as integer sen, no float rounding | AC4, AC25 |
| One receipt under 10 s (NFR1) | AC11 |
| Works offline when local; no data sent out (NFR2) | AC33 |
| Charts readable without colour alone (NFR3) | AC21, AC28 |
| Rejected input gives a message, not a crash | AC1, AC3, AC6, AC8, AC20 |
| Parameterised SQL only | Code review in `docs/controls.md`, not a separate AC |

## 4. Success measures

All are "target, to be confirmed by testing" and the real figure is published even if missed.

| Measure | Target | AC |
|---|---|---|
| Statement month (150+ rows) imported and categorised | under 60 s | AC7 |
| Category correct on the held-out merchant test set (rules only) | at least 85% | AC14 |
| Category correct with the model, same test set | reported against rules; no target, honest result | AC15 |
| Total and date correct on clear sample receipts | at least 80% | AC11 |
| One receipt processed | under 10 s | AC11 |
| Rows lost silently during import | 0 | AC3 |
| User can finish the UAT scenarios without help (real person, later) | 4 of 4 scenarios | UAT |

## 5. The decision each screen supports ("so what?")

| Insight or chart | Decision it supports |
|---|---|
| Total spend and change from last month | Am I spending more than usual? If up sharply, look at the category breakdown to find why. |
| Top category | Where is the biggest saving available? Pick one category to cut or to set a tighter budget for next month. |
| Monthly trend | Is spending drifting up over several months? If yes, review fixed costs, not just one month's treats. |
| Category breakdown | Is the split sensible for my income? Compare against the budget and move limits. |
| Top 5 merchants | Which shops or services should I renegotiate, switch or cancel? |
| Budget progress and over-budget message | Stop or slow spending in that category now, or knowingly raise the limit. |
| Forecast with range (extra) | Do I have room to commit to a new expense next month, using the high end of the range to be safe? |
| Unusual spend flag (extra) | Is this a mistake, a fraud sign or a one-off? Check the transaction and dispute or accept it. |
| Duplicate flag | Was I charged twice? Check and dispute it, or confirm it is genuine and keep. |
| "Needs review" flag on Other | Which merchants should I categorise now so the next import is right without me? |
| Import log (rejected rows and reasons) | Is my source file fixable? Correct the bad rows and re-import, instead of trusting an incomplete month. |

## 6. Out of scope

Bank connections, user accounts, handwritten receipts, multiple currencies (MYR only), mobile app, tax advice, line-item extraction from receipts, multi-user sharing, recurring-bill detection, any hosted storage of real user data.

## 7. Assumptions

1. **Timeline:** about 1 day. If time runs out, core (phases 0-3, 25 ACs) ships alone as v1.0.0 and extras go to v1.1; the plan already names phases 0-3 as the smallest releasable version.
2. **Core categorisation is rules-only.** The model, forecast and unusual-spend are extras, so the core success measure (AC14) is about rules on unseen merchants. The 85% target in the plan is applied to rules-only for core, and re-measured with the model if AC15 is built.
3. **Sample data is made up** (a statement of at least 150 rows with varied merchant spellings, a small receipt set); no real person's data is committed.
4. **Hosted demo** runs on Streamlit Community Cloud with sample data loaded at start; visitor edits and uploads live in the session only and may vanish on restart; the "Use sample files only" notice is always visible. Local run uses a SQLite file.
5. **Tesseract** is available locally and through `packages.txt` on the host, so OCR is feasible in both places; it is still tagged extra for time reasons.
6. **Date reading is day-first** (Malaysian convention). A date that is ambiguous (for example `03/04/2026`) is read as 3 April.
7. **Sign convention:** spending is negative or a debit in the source file; the dashboard shows spending as positive totals. Credits (refunds, salary) are stored but excluded from "spend" totals. A refund therefore reduces nothing in the budget view in v1.0 and is listed as a limitation.
8. **"Full month"** for the forecast means a calendar month with at least one transaction, and the current partial month is excluded.
9. **Duplicate key** is date + amount + merchant after trimming and case-folding the merchant. Two real identical purchases on the same day will be flagged; the user decides.
10. **Confidence for rules** is a fixed value (user rule 1.0, keyword rule 0.9); only the model produces graded confidence. The review threshold for the model is set when AC15 is built and recorded in `docs/methodology.md`.
11. **Over-budget** means spent strictly greater than the limit; budgets are per category per calendar month, with no roll-over.
12. **Power BI** reads the exported/sample CSV; it does not connect to the app or the database.
13. **Language:** English interface; merchant text may be Malay or English.
14. This document is written by an AI persona. Final UAT needs at least one real person (shared standard), and no AI sign-off is recorded in `docs/uat.md`.

## 8. UAT scenarios (from the plan, for the later real-person dry run)

1. Import a statement and fix two categories (AC2, AC3, AC16, AC17).
2. Upload a receipt and confirm it (AC8-AC10; extra, skip if not built).
3. Set a budget and exceed it (AC20, AC21).
4. Export and open the file in a spreadsheet (AC25, AC26).

## 9. Questions

None. Open points were recorded as assumptions above.
