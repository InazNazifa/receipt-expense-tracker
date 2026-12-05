# Changelog

## [Unreleased]

- Power BI: the `DataFolder` parameter now ships with a placeholder path
  (`C:\path\to\receipt-expense-tracker\powerbi\data\`) instead of the author's local folder,
  in the `.pbip`, the re-saved `.pbix` and `powerbi/README.md`.

## [1.0.0] - 2026-12-04

First release. All 34 acceptance criteria in `docs/requirements.md` built; 260 tests pass,
ruff clean. Demo: https://receipt-expense-tracker-demo.streamlit.app

Summary:
- **Import:** statement CSV with column guessing (English/Malay, amount or debit/credit),
  row checks with reasons, integer sen, day-first dates, card-number masking, import log,
  re-import warning (AC1-AC7, AC19, AC31).
- **Receipts:** jpg/png/pdf, PDF text or Tesseract OCR, merchant/date/total parser,
  confirm form; date + total 16/16 clear, 0/3 blurred (AC8-AC11).
- **Categories:** user rules, 90 keyword rules, TF-IDF + logistic regression model, else
  Other for review; corrections become rules. Unseen merchants: 27.5% rules only, 33.9%
  with the model, target 85% missed and published (AC12-AC17).
- **Duplicates, budgets, dashboard, forecast, unusual spend, export, delete all, demo mode,
  no network calls** (AC18-AC33).
- **Power BI** report with matching totals (AC34).
- **Documentation (issue #8):** README (demo link, screenshots, quick start for Windows and
  macOS/Linux, AI-assistance note), user guide screenshots, new `docs/limitations.md` and
  `docs/uat.md` (structure for real UAT; no results yet), maintenance (routine tasks, common
  faults, handover), deployment (secrets, rollback), testing (full-suite results and
  AC-to-test evidence for all 34 ACs), responsible-AI controls, and stale statements fixed
  in design, data dictionary and methodology.

Details by issue:
- Receipt reading and confirm form (issue #7, AC8-AC11): `ocr.py` (upload checks with magic bytes, PDF text layer via pdfplumber, in-memory Pillow clean-up and Tesseract OCR for images and scanned PDFs), `parser.py` (total, date, merchant rules; blanks when not found), `importers.save_confirmed_receipt` (saves only after confirmation, source `receipt`, masked, categorised with rules then the model, duplicate-checked). Upload page: "Upload a receipt" with sample receipts or own jpg/png/pdf, a form pre-filled with merchant/date/total and the read text, Confirm and save / Cancel; only the parsed draft is kept in the session and it is dropped with the uploaded file after either button (AC10). 19 made-up sample receipts from `scripts/make_sample_receipts.py`; `scripts/evaluate_receipts.py`: date + total 16/16 clear (100%), 0/3 blurred, 0.35 s mean per receipt. Docs: methodology, controls, design, testing, user guide, deployment (Tesseract), README, sample README.
- Repository scaffold, CI.
- CSV statement import (issue #1): file and row checks, header guessing (amount or debit/credit), amounts as integer sen, day-first dates, card-number masking, import log. Full SQLite schema with the 10 categories. Seeded sample data generator and made-up sample files. Docs: data dictionary, design, controls, testing.
- Forecast and unusual spend (issue #5, AC22-AC24): 3-month baseline with min-max range, exponential smoothing with 12+ months used only if it beats the baseline on held-back months, median/MAD unusual-spend flag with the reason in words. Docs: methodology (Forecast, Unusual spend).
- Categorisation, corrections and duplicates (issue #2): user merchant rules, then 90 built-in keyword rules (seeded in `sql/schema.sql`), else Other with a review flag; a model slot for issue #5. `correct_category` saves a user rule used by later imports. Duplicate flagging on import, keep/remove of flagged rows, re-import detection by file hash. `scripts/evaluate_rules.py`: rules-only accuracy on hold-out merchants 27.5% (target 85% missed, published in `docs/methodology.md`). AC7 timing 0.06 s for 177 rows.
- Streamlit app (issues #3 and #4): Upload (sample files, column mapping, masked preview, re-import warning, rejected rows, import log), Transactions (sidebar filters, flags in words, category correction in the table, keep/remove duplicates, CSV export with formula escaping, delete all my data), Dashboard (total, month-on-month change, top category, trend, category breakdown, top 5 merchants with labelled bars and tables, forecast, unusual rows), Budgets (limits in RM, progress with spent/remaining/%, over-budget message), About (privacy, limitations, AI assistance). New modules `reports.py`, `export.py`, `budgets.py`, `demo.py`. Demo mode with in-memory sample data per session. Unusual spend no longer checks the catch-all Other category. Fixed leftover merge markers in this file. Docs: README, user guide, deployment, design (screens), controls, data dictionary (export), testing.
- Categorisation model (issue #5, AC15): TF-IDF character n-grams + logistic regression between keyword rules and Other, threshold 0.30 chosen by merchant-grouped CV on training data, committed `models/categoriser.joblib`, `scripts/train.py` (deterministic) and `scripts/evaluate_model.py`. Hold-out merchants: rules only 27.5%, model only 25.8%, rules -> model -> Other 33.9% (coverage 28.9%, auto-categorised accuracy 88.5%), so the model is on by default in `import_csv`. Removed leftover merge-conflict markers in this file. Docs: methodology, design, controls, testing, new maintenance.
- Power BI report (issue #6, AC34): `scripts/export_powerbi.py` writes star-schema CSVs to `powerbi/data/` (fact Transactions with positive spend only, Category, Merchant, made-up Budgets), deterministic and tested so Total Spend per month equals the app's `monthly_spend`. Power BI Project `powerbi/ExpenseTracker.pbip` (TMDL model: Power Query with a `DataFolder` parameter, Date table, 5 relationships, measures Total Spend, Previous Month, Month-on-Month %, Budget, Variance, 3-Month Average; PBIR report: Overview, Category detail, Budget vs actual). `.pbix` and screenshots then saved from Power BI Desktop 2.160; Nov 2026 and six-month totals match the app. Docs: `powerbi/README.md`, design, data dictionary, testing.

### UAT dry-run fixes
- UAT dry-run fixes (issue #9): size message "over the 5 MB limit (5.00 MB)" for CSV and
  receipts; rejected rows give a detailed reason with the bad value (masked, cut to 40
  characters) while the import log still counts short kinds; empty-looking amounts (`()`,
  `RM`) are "missing amount"; demo import log names the start-up history "Demo sample
  history (loaded at start)"; importing a sample month in demo explains why every row is a
  possible duplicate; receipt message "Saved spending of RM x" with the table's signed value;
  About page states the measured categorisation figures (27.5% rules, 33.9% with the model);
  AC7 test times the app's default path with the model. Docs: controls, data dictionary,
  user guide, methodology, testing, limitations.

### Acceptance review fixes
- Dashboard: "N transactions need review" prompt when rows are in Other; one-line "what to
  do" captions under the monthly trend, top merchants, forecast and unusual spending
  (requirements section 5); the forecast says what its range is (lowest to highest of the
  last 3 months, or plus/minus past error for smoothing), not a probability.
