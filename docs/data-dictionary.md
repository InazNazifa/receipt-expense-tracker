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
| txn_date | TEXT, not null | Date of the transaction | ISO date | CSV date column, read day-first (`DD/MM/YYYY`, `YYYY-MM-DD`, `DD-Mon-YYYY`) |
| merchant | TEXT, not null | Who was paid | any text; 12+ digit runs masked | CSV import: same as the cleaned description (statements have no merchant column) |
| description | TEXT, not null | Statement text | any text; whitespace collapsed; 12+ digit runs masked to last 4 | CSV description column |
| amount_sen | INTEGER, not null | Amount in sen | -9,999,999,999 to 9,999,999,999; negative = spending | CSV amount, or credit minus debit |
| category_id | INTEGER, FK categories | Category | 1-10, or empty until categorised | issue #2 (categorisation); empty after issue #1 |
| confidence | REAL | How sure the category is | 0 to 1, or empty | issue #2 (rule 1.0 / 0.9, model graded) |
| category_source | TEXT | What set the category | `rule`, `model`, `user`, or empty | issue #2 |
| needs_review | INTEGER | Category is a guess the user should check | 0, 1 (default 0) | issue #2 (set when the result is "Other") |
| source | TEXT, not null | How the row came in | `csv`, `receipt`, `manual` | importer (`csv`) |
| file_hash | TEXT | SHA-256 of the file it came from | 64 hex chars, or empty | importer |
| is_duplicate_flag | INTEGER | Same date, amount and merchant as an earlier row | 0, 1 (default 0) | issue #2 (duplicate check) |
| created_at | TEXT, not null | When the row was saved (UTC) | `YYYY-MM-DD HH:MM:SS` | database default |

Indexes: `txn_date`; `(txn_date, amount_sen, merchant)` for the duplicate check.

## categories

Fixed list, seeded by the schema. Ids are fixed so code and tests can refer to them.

| Column | Type | Meaning | Allowed values |
|---|---|---|---|
| id | INTEGER PK | Category id | 1 Food, 2 Groceries, 3 Transport, 4 Utilities, 5 Housing, 6 Health, 7 Shopping, 8 Entertainment, 9 Education, 10 Other |
| name | TEXT, unique | Category name | the 10 names above |

## merchant_rules

Text patterns that decide a category (used from issue #2).

| Column | Type | Meaning | Allowed values |
|---|---|---|---|
| id | INTEGER PK | Rule id | auto |
| pattern | TEXT, not null | Text to look for in the merchant | any text |
| category_id | INTEGER, FK categories, not null | Category to give | 1-10 |
| created_by | TEXT, not null | Who made the rule | `seed` (built-in keyword), `user` (from a correction) |

Unique on `(pattern, created_by)`.

## budgets

Monthly limit per category (used from issue #4).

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
| file_name | TEXT, not null | Name of the uploaded file | any text |
| file_hash | TEXT, not null | SHA-256 of the file's bytes (for the "already imported" warning, AC19) | 64 hex chars |
| imported_at | TEXT, not null | When (UTC) | `YYYY-MM-DD HH:MM:SS` |
| rows_ok | INTEGER, not null | Rows saved | 0 or more |
| rows_rejected | INTEGER, not null | Rows rejected | 0 or more; rows_ok + rows_rejected = data rows |
| reason_summary | TEXT, not null | Count per reason, most common first | e.g. `bad date: 2; empty description: 1`, or `none` |

Row rejection reasons: `bad date`, `empty description`, `non-numeric amount`,
`amount out of range`, `missing amount`, `wrong number of columns`.

## Sample files

See `data/sample/README.md`. `transactions.csv` columns: `txn_date` (ISO), `merchant`
(clean name), `description` (statement text, masked), `amount_rm` (text, 2 decimals, signed),
`amount_sen` (integer), `category` (true label). `categorisation_labelled.csv` columns:
`description`, `merchant`, `category`, `split` (`train` or `holdout`, split by merchant).
