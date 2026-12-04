# Design

Status: issue #1 (CSV import, database, sample data). Later issues extend this page.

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
  I -->|categorise hook, issue #2| C[categorise.py]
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
  T --> K[categorise hook, optional]
  K --> W[one DB transaction:<br/>insert rows + import_log]
  J --> W
```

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
| Category fields empty after issue #1; `categorise` callback in `import_csv` | Keeps issue #1 small; issue #2 passes its function without changing the importer or the schema. |
| Whole import is one database transaction | Either every good row and the log row are saved, or none. |
| File-level rejections write no `import_log` row | AC1 says "nothing is saved". |
| All tables created up front, `CREATE TABLE IF NOT EXISTS` | Later issues do not need migrations; running the schema twice is safe. Added `needs_review` (AC13) and `import_log.file_hash` (AC19) to the plan's model for this reason. |
| Named queries in `sql/reports.sql`, loaded by `db.read_query` | SQL stays in `.sql` files (shared standard) and is tested. |
| Sample data from a seeded script, committed | Anyone can regenerate it and a test proves the committed files match. |
| Forecast (issue #5): baseline = mean of last 3 full months, range = their min-max; SES only with 12+ months and only if it wins on 6 held-back months (rolling one-step MAE) | Min-max needs no assumption on 3 points and is what the user really spent; SES is a few lines, so no statsmodels. Details: `docs/methodology.md`. |
| Forecast takes `today` as a parameter | The current partial month is excluded; tests fix the date. |
| Unusual spend (issue #5): robust z = 0.6745 x (x - median) / MAD > 3.5 against earlier rows of the same category, 10+ entries; MAD = 0 falls back to 3x median | Median and MAD are not dragged by the outliers they are looking for; earlier rows only, so a flag never changes later. |
| `forecast.py` and `unusual.py` take a pandas DataFrame, not a DB connection | Pure functions, easy to test; the screen reads the rows and passes them in. |
