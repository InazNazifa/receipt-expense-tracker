# Data dictionary

Database: SQLite, created by `sql/schema.sql` (run by `expenses.db.connect`). All five tables
exist from the first version so later features do not need migrations.

Conventions: money is **INTEGER sen** (RM 1.00 = 100) everywhere; spending is negative and
income (salary, refunds) positive. Dates are ISO text `YYYY-MM-DD`. Flags are `0`/`1`.

## transactions

One row per money movement.

| Column | Type | Meaning | Allowed values | Source |
|---|---|---|---|---|
| id | INTEGER PK | Row id | auto | database |
| txn_date | TEXT, not null | Date of the transaction | ISO date | CSV date column, read day-first (`DD/MM/YYYY`, `YYYY-MM-DD`, `DD-Mon-YYYY`); receipt: the confirmed date |
| merchant | TEXT, not null | Who was paid | any text; 12+ digit runs masked | CSV import: same as the cleaned description (statements have no merchant column); receipt: the confirmed merchant |
| description | TEXT, not null | Statement text | any text; whitespace collapsed; 12+ digit runs masked to last 4 | CSV description column; receipt: same as merchant |
| amount_sen | INTEGER, not null | Amount in sen | -9,999,999,999 to 9,999,999,999; negative = spending | CSV amount, or credit minus debit; receipt: minus the confirmed total |
| category_id | INTEGER, FK categories | Category | 1-10 (empty only if imported with `categorise=None`) | `categorise.py`: user rule, keyword rule, model (`model.py`, confidence 0.30 or more), else 10 Other; or the user's correction |
| confidence | REAL | How sure the category is | 0 to 1 | user rule or correction 1.0; keyword rule 0.9; Other (nothing matched) 0.0; model: its top class probability (0.30 to 1) |
| category_source | TEXT | What set the category | `rule` (built-in keyword, or the Other fallback), `model`, `user` (correction or the user's saved rule) | `categorise.py` |
| needs_review | INTEGER | Category is a guess the user should check | 0, 1 (default 0) | 1 when no rule matched and the model was not confident enough, so the row became Other; cleared by a correction |
| source | TEXT, not null | How the row came in | `csv`, `receipt`, `manual` | importer (`csv`), `save_confirmed_receipt` (`receipt`); `manual` is allowed by the schema but no screen uses it in v1.0.0 |
| file_hash | TEXT | SHA-256 of the file it came from | 64 hex chars, or empty | importer; empty for receipts (no file is kept) |
| is_duplicate_flag | INTEGER | Same date, amount and merchant (trimmed, case-folded) as a saved row or an earlier row in the same file | 0, 1 (default 0) | `duplicates.flag_duplicates` on import; cleared by `keep_duplicate` |
| created_at | TEXT, not null | When the row was saved (UTC) | `YYYY-MM-DD HH:MM:SS` | database default |

Indexes: `txn_date`; `(txn_date, amount_sen, merchant)` for the duplicate check.

## categories

Fixed list, seeded by the schema. Ids are fixed so code and tests can refer to them.

| Column | Type | Meaning | Allowed values |
|---|---|---|---|
| id | INTEGER PK | Category id | 1 Food, 2 Groceries, 3 Transport, 4 Utilities, 5 Housing, 6 Health, 7 Shopping, 8 Entertainment, 9 Education, 10 Other |
| name | TEXT, unique | Category name | the 10 names above |

## merchant_rules

Text patterns that decide a category. A pattern matches when it appears in the merchant as
whole words, ignoring case; the longest matching pattern wins; `user` rules are checked before
`seed` rules.

| Column | Type | Meaning | Allowed values |
|---|---|---|---|
| id | INTEGER PK | Rule id | auto |
| pattern | TEXT, not null | Text to look for in the merchant | lower case; `seed`: a keyword such as `restoran`; `user`: the corrected merchant, case-folded, trailing `REF<digits>` removed |
| category_id | INTEGER, FK categories, not null | Category to give | 1-10 |
| created_by | TEXT, not null | Who made the rule | `seed` (built-in keyword), `user` (from a correction) |

Unique on `(pattern, created_by)`. The 90 `seed` rows are inserted by `sql/schema.sql`
(the only list of built-in keywords). A second correction of the same merchant updates the
user rule's category.

## budgets

Monthly limit per category, set on the Budgets page (AC20). Demo mode adds four for the
latest sample month (`demo.DEMO_BUDGETS_SEN`).

| Column | Type | Meaning | Allowed values |
|---|---|---|---|
| id | INTEGER PK | Budget id | auto |
| category_id | INTEGER, FK categories, not null | Category | 1-10 |
| month | TEXT, not null | Calendar month | `YYYY-MM` |
| limit_sen | INTEGER, not null | Limit in sen | greater than 0 |

Unique on `(category_id, month)`.

## import_log

Audit trail: one row per import (AC5). Files rejected as a whole (wrong type, too big, empty,
no usable columns) save nothing, so they write no log row.

| Column | Type | Meaning | Allowed values |
|---|---|---|---|
| id | INTEGER PK | Import id | auto |
| file_name | TEXT, not null | Name of the uploaded file | any text; in demo mode the history loaded at start is named `Demo sample history (loaded at start)` (`demo.DEMO_LOG_NAME`) |
| file_hash | TEXT, not null | SHA-256 of the file's bytes (for the "already imported" warning, AC19) | 64 hex chars |
| imported_at | TEXT, not null | When (UTC) | `YYYY-MM-DD HH:MM:SS` |
| rows_ok | INTEGER, not null | Rows saved | 0 or more |
| rows_rejected | INTEGER, not null | Rows rejected | 0 or more; rows_ok + rows_rejected = data rows |
| reason_summary | TEXT, not null | Count per reason, most common first | e.g. `bad date: 2; empty description: 1`, or `none` |

Row rejection kinds (counted in `reason_summary`): `bad date`, `empty description`,
`non-numeric amount`, `amount out of range`, `missing amount`, `wrong number of columns`.
The detailed reason with the bad value is shown on screen only, not stored (see
`docs/controls.md`).

## Sample files

See `data/sample/README.md`. `transactions.csv` columns: `txn_date` (ISO), `merchant`
(clean name), `description` (statement text, masked), `amount_rm` (text, 2 decimals, signed),
`amount_sen` (integer), `category` (true label). `categorisation_labelled.csv` columns:
`description`, `merchant`, `category`, `split` (`train` or `holdout`, split by merchant).
`receipts/labels.csv` columns: `file`, `quality` (`clear`/`blurred`), `merchant`, `date` (ISO),
`total_sen` (integer, empty = no total on the receipt), `case`.

## Export file (Transactions page, AC25)

`transactions.csv`, UTF-8 with a byte-order mark, one row per transaction shown after the
filters, columns in this order:

| Column | Meaning |
|---|---|
| id, txn_date, merchant, description, amount_sen, confidence, category_source, needs_review, source, is_duplicate_flag, file_hash, created_at | as in `transactions` above |
| amount_rm | amount in RM as text with 2 decimals, signed (`-12.50`); made from `amount_sen` with `Decimal`, so it reads back to the same sen |
| category | category name instead of `category_id` |

`merchant` and `description` values starting with `=`, `+`, `-`, `@`, tab or carriage return
have a `'` added in front (formula escaping, AC26); see `docs/controls.md`.

## Power BI tables (`powerbi/data/`, issue #6)

Written by `scripts/export_powerbi.py` from `data/sample/transactions.csv`. UTF-8, comma
separated, LF line endings, header row. Money is text with two decimals in RM (made from
integer sen, no floats). Model, relationships and measures: `powerbi/README.md`.

### fact_transactions.csv (Power BI table `Transactions`)

One row per spending transaction. Credits (salary, refunds) are left out (assumption 7).

| Column | Type | Meaning | Allowed values |
|---|---|---|---|
| txn_id | integer | Row number in `transactions.csv` (header not counted) | 1 to 1,027, unique; gaps where a credit was left out |
| date | date `YYYY-MM-DD` | Transaction date | Jun to Nov 2026 in the sample |
| merchant_key | integer | Merchant, FK to `dim_merchant` | 1 to 68 |
| category_key | integer | Category, FK to `dim_category` | 1-10 |
| amount_rm | decimal, 2 places | Spend as a **positive** number | greater than 0 |

### dim_category.csv (`Category`)

| Column | Type | Meaning | Allowed values |
|---|---|---|---|
| category_key | integer | Same id as the `categories` table | 1-10 |
| category | text | Category name | the 10 names in `categories` |

### dim_merchant.csv (`Merchant`)

| Column | Type | Meaning | Allowed values |
|---|---|---|---|
| merchant_key | integer | Merchant id, in alphabetical (case-sensitive) order of name | 1 to 68 in the sample |
| merchant | text | Clean merchant name from `transactions.csv` | made-up names |

### budgets.csv (`Budgets`)

Made-up monthly limits, the same each month, one row per category per month (60 rows).

| Column | Type | Meaning | Allowed values |
|---|---|---|---|
| month_start | date `YYYY-MM-01` | First day of the budget month | each month in the data |
| category_key | integer | FK to `dim_category` | 1-10 |
| budget_rm | decimal, 2 places | Monthly limit in RM | greater than 0 |

Unique on `(month_start, category_key)`. Maps to the app's `budgets` table as
`month = month_start[:7]`, `limit_sen = budget_rm x 100`.

### Date (built in Power Query, no file)

| Column | Type | Meaning |
|---|---|---|
| Date | date, key | Every day from the 1st of the first month to the last day of the last month in Transactions |
| Month Start | date | First day of the month |
| Month Number | integer, hidden | `YYYYMM`, sort order for Month |
| Month | text | e.g. `Jun 2026` |
| Year | integer | e.g. `2026` |
