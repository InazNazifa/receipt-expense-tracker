# User acceptance testing (UAT)

Status: **not yet run with a real tester.** This page holds the structure only. Results,
tester and sign-off are filled in by hand after a real person (not the author, not an AI)
has tried the app. Nothing below is a result until a tester's name or role and a date are
written next to it.

Scenarios come from `docs/requirements.md` section 8. Success measure (requirements
section 4): a real user finishes **4 of 4** scenarios without help.

## Scenarios and results

Tester: record a role or first name only, and only with the tester's permission.

| # | Scenario | Steps | Expected | Actual | Pass/Fail | Tester | Date |
|---|---|---|---|---|---|---|---|
| 1 | Import a statement and fix two categories (AC2, AC3, AC16, AC17) | Upload page: sample file `statement_bank_a_2026_11.csv`, check columns, Import. Transactions page: change the category of two rows marked "needs review". | Rows saved and rejected counts shown; columns guessed correctly; both category changes kept after moving to another page and back; the flag "needs review" gone on those rows. | | | | |
| 2 | Upload a receipt and confirm it (AC8, AC9, AC10) | Upload page, lower half: sample receipt, Read receipt, check and correct the form, Confirm and save. Repeat with another receipt and press Cancel. | Merchant, date and total pre-filled (blank if not found); after Confirm one new row appears on Transactions; after Cancel nothing is added. | | | | |
| 3 | Set a budget and exceed it (AC20, AC21) | Budgets page: month Nov 2026, pick a category, enter a limit lower than its spend (for example Food RM 500), Save budget. Also try `0`. | Bar with "Spent RM x of RM y, RM z left (n% used)"; red message "Over budget by RM x.xx"; `0` refused with a message. | | | | |
| 4 | Export and open the file in a spreadsheet (AC25, AC26) | Transactions page: set a date range, Export these rows as CSV, open the file in Excel or Google Sheets. | Same number of rows as the table; every field present; amounts readable; no cell runs as a formula. | | | | |

## Real-UAT script (for the tester, about 15 minutes)

Thank you for helping. You do not need any technical knowledge. You are testing the app, not
yourself: if something is confusing, that is a useful result. Please say out loud what you
are thinking, and do not ask for help unless you are stuck for more than a minute.

**Before you start**

- Open <https://receipt-expense-tracker-demo.streamlit.app> on a computer (Chrome, Edge or
  Firefox). If it says the app is asleep, click the button and wait about a minute.
- **Use only the sample files offered inside the app.** Do not upload your own statements
  or receipts: this is a public test server.
- The app already contains six months of made-up spending. Pages are in the left sidebar.

**Task 1: bring in a statement and fix categories (about 5 minutes)**

1. Go to **Upload**. Choose **Use a sample file** and pick `statement_bank_a_2026_11.csv`.
2. Look at the preview and the column choices. Do they look right? Click **Import**.
3. Read the message. How many rows were saved? Were any rejected?
4. Go to **Transactions**. Find two rows that say **needs review**.
5. Change each one's category to what you think is right.
6. Go to another page and come back. Are your two changes still there?

**Task 2: add a receipt (about 3 minutes)**

1. Go back to **Upload** and scroll to **Upload a receipt**.
2. Choose **Use a sample receipt**, pick any one, click **Read receipt**.
3. Check the merchant, date and total. Correct anything that looks wrong, then click
   **Confirm and save**.
4. Read a second receipt, but this time click **Cancel**. Was anything added?

**Task 3: set a budget (about 3 minutes)**

1. Go to **Budgets**. Pick the month **2026-11**.
2. Choose **Food**, type `500` as the monthly limit, click **Save budget**.
3. What does the page tell you about Food? Is it clear whether you are over budget, and by
   how much?
4. Try saving a limit of `0`. What happens?

**Task 4: export (about 3 minutes)**

1. Go to **Transactions**. In the sidebar, set the date range to November 2026 only.
2. Click **Export these rows as CSV** and open the file in Excel or Google Sheets.
3. Does the number of rows look the same as on screen? Can you read the amounts?

**Afterwards (1 minute)**

- Which task was hardest, and why?
- Was any word or message unclear?
- Would you use this for your own spending? What would stop you?

The person running the session writes what happened in the table above (Actual, Pass/Fail),
the tester's role or first name (with permission) and the date.

## Feedback and follow-up

| # | Feedback from the tester | Action | Issue / commit |
|---|---|---|---|
| | | | |

## Sign-off

To be completed by the real tester or stakeholder. An AI persona never signs off.

| Name or role | Date | Decision (accept / accept with changes / reject) | Comments |
|---|---|---|---|
| | | | |

## Pre-UAT dry run (AI)

The main session will paste the AI dry-run report here. It was produced by an AI persona
walking through the scenarios before the real session, to catch obvious problems. **It is
NOT a UAT result and NOT a sign-off.**

Run 2026-12-04 by the az-user AI persona on main at `9a7ed29` (before the issue #9 fixes),
Windows 10, Python 3.12.14.

Persona: AI end user, not a real person. Not a sign-off and not a replacement for UAT with a real user.

Setup: README steps checked. `.venv` (Python 3.12.14, Streamlit 1.68.0, pandas 3.1.2) already present; did not create a venv. `pytest -q`: 256 passed. `ruff check .`: all checks passed. `streamlit run app.py` started headless: `/_stcore/health` = ok, HTTP 200. Tesseract found at `C:\Program Files\Tesseract-OCR\tesseract.exe`.

Method: `streamlit.testing.v1.AppTest` in demo mode (throwaway scripts kept outside the repo). Upload-page file inputs cannot be driven by AppTest, so those cases call `read_upload` / `import_csv` / `extract_text` with the same bytes the Upload page would pass. Export bytes come from `export.to_csv_bytes` (the same function the download button uses), parsed with pandas.

Harness notes: first run had six failures, all caused by my harness or my expectations (form inputs were reset by an extra rerun before submit; one test CSV line was malformed; three expectations were wrong). Those were corrected and the scenarios re-run; the table shows the corrected run only. UAT1d edited categories through `correct_category` (the same function the table calls), not by typing into the table widget.

### Results

| ID | Scenario | Expected | Actual | Pass/Fail |
|---|---|---|---|---|
| UAT1a | Import statement A (Nov, 177 rows) from Upload | Success message with rows saved/rejected counts and 0 rejected | Imported 'statement_bank_a_2026_11.csv': 177 rows saved, 0 rejected, out of 177 data rows. | Pass |
| UAT1b | Same import: rows that already exist are flagged | Info that rows are flagged as possible duplicates (Nov rows overlap demo history) | ['177 rows are flagged as possible duplicates. Check them on the Transactions page.', 'Demo mode: sample data. Changes last for this browser session o... | Pass |
| UAT1c-probe | Probe whether AppTest can edit the category table | Information only | has set_value=True | Pass |
| UAT1d | Fix two categories on Transactions; persists after reload, source=user, confidence 1.0 | Both categories changed and kept; source user; confidence 1.0 | categories now ['Health', 'Education'], category_source=user, confidence=1.0 | Pass |
| UAT1e | AC17: correction applies to the same merchant on the next import | Same merchant (KOPITIAM LIMA BINTANG PENANG / IBG KOPITIAM LIMA BINTANG) in a new import gets Education; varia... | merchant 'KOPITIAM LIMA BINTANG': rows in next import ['Education'] | Pass |
| UAT2 | Upload sample receipt r01, check prefill, confirm | Merchant/Total/Date prefilled; one row saved; message with category | prefill=('KEDAI RUNCIT SRI MURNI', '44.79', '2026-11-03'); message: ['Saved: KEDAI RUNCIT SRI MURNI, 2026-11-03, RM 44.79, category Groceries.']; rows... | Pass |
| UAT2b | Receipt with no total (r06) is left blank for the user | Total field blank | blank total prefill='' | Pass |
| UAT2c | Bad total typed in receipt form | Clear error, nothing saved | errors=['The total is not a number. Enter it like 12.50.'] | Pass |
| UAT3 | Cancel a receipt | Nothing saved, draft cleared | rows 1027->1027; success=['Cancelled. Nothing was saved.']; draft kept=False | Pass |
| UAT4 | Set Food budget RM 10 for latest month and exceed it | Saved message and 'Over budget by RM x.xx' | month=2026-11; success=['Saved: Food 2026-11, limit RM 10.']; warnings=['Over budget by RM 1,653.93'] | Pass |
| BAD-budget | Zero, negative, text, empty, comma and 3-decimal limits | 0/-5/abc/empty refused with message; 1,250.50 accepted | {"0": ["The limit must be more than RM 0.00.", "Over budget by RM 663.93"], "-5": ["The limit must be more than RM 0.00.", "Over budget by RM 663.93"]... | Pass |
| UAT5 | Dashboard total equals independent sum of sample spending | Total equals sum of negative amounts in transactions.csv | total metric=RM 62,735.55 independent=RM 62,735.55; forecast text found=['Next month: about RM 10,391.12 (likely range RM 9,820.95 to RM 10,932.86), f... | Pass |
| UAT5b | Next-month forecast with 6 months of data | Shows a number with a likely range | markdown with forecast: ['Next month: about RM 10,391.12 (likely range RM 9,820.95 to RM 10,932.86), from 6 full months. Baseline: average of the last... | Pass |
| UAT7a | Date filter applies to Dashboard (Sep 2026 only) | Dashboard total equals independent Sep sum; Transactions count agrees | filtered Sep total metric=RM 10,419.56 expected=RM 10,419.56; transactions caption=['161 transactions. Change a category in the table to correct it; t... | Pass |
| UAT7b | Category filter on Transactions | Filtered count shown and dashboard follows | food-only: transactions caption=['466 transactions. Change a category in the table to correct it; the same merchant gets that category on later import... | Pass |
| UAT7c | Filters that match nothing (Health in Jun 1-2) | 'No transactions match the filters.' not an error | texts=Apply to Transactions, Dashboard and the export. / No transactions match the filters. / Demo mode: sample data. Changes last for this browser se... | Pass |
| UAT8 | Delete all my data (typed word, then dashboard) | Button disabled until DELETE typed; dashboard shows No data yet | disabled before typing=True, with 'delete'=True; dashboard: 'No data yet, load the sample or import a CSV.\nDemo mode: sample data. Changes last for t... | Pass |
| UAT8b | Out of order after delete-all: visit every page | No crash; empty-state messages | {"Transactions": "ok", "Budgets": "ok", "Upload": "ok", "About": "ok"}; budgets page: 'A monthly limit per category. Uses all spending in the month; t... | Pass |
| UAT8c | Confirm receipt without reading one first | No Confirm button, nothing to save | Confirm visible without a read: False | Pass |
| UAT9a | Import the same file a second time (AC19) | Warning naming the earlier import; Import disabled until ticked | warning=["This file was already imported as 'statement_bank_c_2026_09.csv' on 2026-12-04 13:12:02 UTC (161 rows). Importing it again adds every row a ... | Pass |
| UAT9b | Tick 'Import it again anyway' and import | Rows added a second time, flagged as duplicates | rows 1188->1349; info=['161 rows are flagged as possible duplicates. Check them on the Transactions page.', 'Demo mode: sample data. Changes last for ... | Pass |
| BAD-1a | Empty CSV (0 bytes) | Plain message containing 'The file is empty.', no crash | ImportProblem: The file is empty. | Pass |
| BAD-1b | Whitespace-only CSV | Plain message containing 'The file is empty.', no crash | ImportProblem: The file is empty. | Pass |
| BAD-1c | Header-only CSV | Plain message containing 'no data rows', no crash | ImportProblem: The file has a header row but no data rows. | Pass |
| BAD-2a | Wrong file type: .txt | Plain message containing '.csv', no crash | ImportProblem: 'notes.txt' is not a .csv file. Please upload a CSV statement. | Pass |
| BAD-2b | Wrong file type: .xlsx | Plain message containing '.csv', no crash | ImportProblem: 'stmt.xlsx' is not a .csv file. Please upload a CSV statement. | Pass |
| BAD-2c | Renamed binary (MZ header) named .csv | Plain message containing 'binary', no crash | ImportProblem: The file does not look like a text CSV (it contains binary data). | Pass |
| BAD-2d | Latin-1 bytes not valid UTF-8 or cp1252 | No crash | ImportProblem: The file does not look like a text CSV (unreadable characters). | Pass |
| BAD-3 | Five-megabyte limit (5 MB + 1 byte) | Plain message containing 'limit is 5 MB', no crash | ImportProblem: The file is 5.0 MB. The limit is 5 MB. | Pass |
| BAD-4 | Wrong columns: no date/description/amount header | Clear message naming missing fields, nothing saved | Could not find a column for: date, description, amount (or debit/credit). Columns in the file: Foo, Bar, Baz. Please choose them by hand. | Pass |
| ODD-1 | Odd dates and amounts (AC3, AC4) in one CSV | Each bad row listed once with a reason; good rows saved; rows_ok + rows_rejected = data rows (16) | ok=8, rejected=8, data rows=16; reasons={2: 'bad date', 3: 'bad date', 8: 'non-numeric amount', 9: 'non-numeric amount', 10: 'missing amount', 12: 'am... | Pass |
| ODD-2 | Card number inside a description is masked before saving (AC31) | CARD ************1111 PAYMENT | CARD ************1111 PAYMENT | Pass |
| ODD-3 | parse_amount on odd values | RM 12.5 -> 1250; (45.00) and -45.00 both -4500; 12,50 refused or read clearly | {'RM 12.5': 1250, '(45.00)': -4500, '-45.00': -4500, '1,234.50': 123450, '99,999,999.99': 9999999999, '100,000,000.00': 'ValueError: amount out of ran... | Pass |
| ODD-4 | parse_date on odd dates (day-first) | 03/04/2026 = 2026-04-03; impossible 31/02 refused; 2-digit year refused or noted | {'31/02/2026': 'ValueError: bad date', '03/04/2026': '2026-04-03', '2026-11-04': '2026-11-04', '04-Nov-2026': '2026-11-04', '04/11/26': 'ValueError: b... | Pass |
| EXP-1 | Formula-like merchant in export (AC26) | Merchant starts with an apostrophe so it is inert | ['\'=HYPERLINK("http://x","y")'] | Pass |
| EXP-2 | Export row count equals rows shown | 8 rows | 8 | Pass |
| EXP-3 | Amounts round-trip to the same sen (AC25) | No mismatches | mismatches=[] | Pass |
| BAD-5 | Sample bad_rows.csv imported from the Upload page | 6 rows saved, 7 rejected, each with row number and reason | Imported 'bad_rows.csv': 6 rows saved, 7 rejected, out of 13 data rows. / rejected table: [' imported_at ... reason_summary\n0 2026-12-04 13:12:09 ...... | Pass |
| EXP-4 | Export on Transactions page (download bytes via export.to_csv_bytes) | rows equal to table count caption ['1033 transactions. Change a category in the table to correct it; the same ... | 1033 rows exported | Pass |
| RC-1 | Wrong file type for receipt (.txt) | Message containing 'is not a .jpg, .png or .pdf', no crash | 'slip.txt' is not a .jpg, .png or .pdf file. | Pass |
| RC-2 | Renamed .exe named .png (wrong magic) | Message containing 'not really a .png', no crash | 'slip.png' is not really a .png file (its content does not match the name). | Pass |
| RC-3 | Truncated PNG | Message containing 'could not be read', no crash | The image could not be read. It may be damaged. | Pass |
| RC-4 | Empty receipt file | Message containing 'The file is empty.', no crash | The file is empty. | Pass |
| RC-5 | Receipt over 5 MB | Message containing 'limit is 5 MB', no crash | The file is 5.0 MB. The limit is 5 MB. | Pass |
| RC-6 | Corrupt PDF | Message containing 'could not be read', no crash | The PDF could not be read. It may be damaged. | Pass |
| RC-7 | Sample text-layer PDF r14 read directly | Some text found | KEDAI CERMIN MATA TERANG / 6 Jalan Pantai, Kuantan / Tel: 03-5555 0000 / Date: 20/11/2026 / ---------------------------------------- / Lens cleaning k... | Pass |
| RC-8 | Sample scanned PDF r16 read by OCR | Some text found | KEDAI KAIN INDAH SUTERA / 14 Jalan Tuanku, Kuala Terengganu / Tel: 03-5555 0000 / / Date: 23/11/2026 / / Kain batik 2m 48.00 / Benang 3.50 / SUBTOTAL ... | Pass |
| LOCAL-1 | Local mode start (DEMO_MODE=0, DB path set) | Starts; sidebar says local mode; no sample data | ['Local mode: data saved in D:\\Temp\\claude\\s\\509097960956\\scratchpad\\uat\\local_test.db'] | Pass |

### Not run

- Unusual-spend flags (AC24), the exact-limit no-warning case (AC21), forecast with 0-2 months (AC22) and the 24-month smoothing check (AC23).
- Real file upload through the browser widget, a PDF over 5 pages, and a real CSV in the 5 MB range via the UI.
- Network calls (AC33) and Power BI (AC34).
- Opening the export in a spreadsheet; I parsed it with pandas only.

### Confusing points (what I saw)

1. "The file is 5.0 MB. The limit is 5 MB." (BAD-3, RC-5) reads as a contradiction for a file just over the limit. Say how far over it is, or name the exact size.
2. Import rejection reasons are bare labels: "wrong number of columns" and "non-numeric amount" give no expected count or the bad value, so a user cannot tell what to fix in the file (ODD-1). "missing amount" and "non-numeric amount" also overlap for an empty cell.
3. Demo Import log lists `transactions.csv` as an import, though the visitor never imported it. Looks like the user's own history.
4. Importing a sample month in demo flags all 177 rows as possible duplicates (UAT1b). The info line says "check them", but nothing says why the whole month matches the demo history.
5. Forecast text uses "Baseline: average of the last 3 full months" and "full months" with no definition on the page (UAT5b).
6. Transactions caption repeats the same sentence on every page view. "the same merchant gets that category" is narrower than it sounds: "KOPITIAM LIMA BIN" did not get the correction; the model gave it Food at confidence 0.30 (checked in a separate run; I did not check whether that row carries a review flag).
7. Export escapes leading "=" by adding an apostrophe, so the merchant shows as `'=HYPERLINK(...)`. Correct by design, but the user sees a stray apostrophe. The user guide says it, but only in the Export step.
8. Receipt confirm message says "Saved: ..., RM 44.79" with a positive amount for spending; the table shows it as negative. Units are there, sign is not consistent.
9. README: `DEMO_URL_TBD` placeholder in the demo link. README local-mode command (`DEMO_MODE=0 streamlit run app.py`) writes to `data/private/expenses.db` inside the repo; I tested local mode only with `EXPENSES_DB_PATH` set to scratch, to avoid writing to the repo.

### Environment note

One combined shell command was blocked by the permission classifier (it included a process kill). I re-ran the read-only checks separately. The Streamlit server I started was bounded by a 60 s `timeout`, so it exits on its own; I killed nothing.

**Follow-up:** confusing points 1-5, 8 and 9 were fixed in issue #9 (PR #10); 6 and 7 are
by design and explained in the user guide.
