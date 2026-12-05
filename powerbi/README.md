# Power BI report (AC34)

A Power BI Project (`ExpenseTracker.pbip`) on the made-up sample history
(`data/sample/transactions.csv`, June to November 2026). The semantic model is stored as
TMDL and the report as PBIR, so both are plain text and reviewable in git.

```
powerbi/
  ExpenseTracker.pbip                 open this in Power BI Desktop
  ExpenseTracker.SemanticModel/       model: tables, Power Query (M), relationships, DAX
    definition.pbism
    definition/database.tmdl, model.tmdl, expressions.tmdl, relationships.tmdl, tables/*.tmdl
  ExpenseTracker.Report/              report pages and visuals (PBIR)
    definition.pbir
    definition/report.json, version.json, pages/...
    StaticResources/SharedResources/BaseThemes/CY25SU12.json   Power BI's built-in theme
  data/                               CSVs written by scripts/export_powerbi.py
```

## Refresh

1. From the repo root: `python scripts/export_powerbi.py` (rewrites `powerbi/data/*.csv`;
   same input gives the same files, checked by `tests/test_export_powerbi.py`).
2. Open `powerbi/ExpenseTracker.pbip` in Power BI Desktop.
3. **Set the data folder:** Transform data > Edit parameters > `DataFolder`. The default is
   the placeholder `C:\path\to\receipt-expense-tracker\powerbi\data\`. Change it to the full
   path of your own `powerbi\data\` folder, keeping the trailing backslash. The saved `.pbix`
   opens with its data already loaded; the folder is only needed to refresh.
4. Home > Refresh.

## Model

Star schema: one fact table, three dimensions, and a budget table at a coarser grain
(category x month).

```mermaid
erDiagram
    Date ||--o{ Transactions : "Date = date"
    Category ||--o{ Transactions : category_key
    Merchant ||--o{ Transactions : merchant_key
    Category ||--o{ Budgets : category_key
    Date ||--o{ Budgets : "Date = month_start"
    Transactions {
        int txn_id
        date date
        int merchant_key
        int category_key
        decimal amount_rm "positive spend"
    }
    Budgets {
        date month_start "1st of month"
        int category_key
        decimal budget_rm
    }
    Category { int category_key  string category }
    Merchant { int merchant_key  string merchant }
    Date { date Date  date Month_Start  int Month_Number  string Month  int Year }
```

| Table | Source | Grain | Notes |
|---|---|---|---|
| Transactions | `fact_transactions.csv` | one spending transaction | `amount_rm` is spend as a positive number. Credits (salary, refunds) are left out, as in the app's spend totals (requirements assumption 7). `txn_id` = row number in `transactions.csv`. |
| Category | `dim_category.csv` | category | Same ids as the app's `categories` table. |
| Merchant | `dim_merchant.csv` | merchant | Keys in alphabetical order. |
| Budgets | `budgets.csv` | category x month | Made-up limits, the same every month (see `MONTHLY_BUDGET_RM` in the script). `month_start` is the first of the month. |
| Date | built in Power Query from Transactions | day | First day of the first month to last day of the last month. Marked as date table. `Month` ("Jun 2026") sorts by `Month Number` (202606). |

**Relationships** are all many-to-one, single direction, from the dimension to the fact:
Transactions to Date, Category and Merchant; Budgets to Category and Date. Budgets joins to
`Date[Date]` on the first day of the month, so filtering a month (or a year) filters budgets
and spend the same way.

**Why there is no ambiguous path:** Transactions and Budgets are never joined to each other.
Both are on the "many" side, and filters only flow from Date and Category outwards, so there
is exactly one path from any dimension to each table. Merchant filters Transactions only; a
merchant has no budget, so the Budget measure ignores a merchant filter (by design).

**Power Query steps** (every table): read the CSV as UTF-8, promote headers, trim every text
value (`Text.Trim`), then set types with culture `en-US` so `2026-06-01` and `1500.00` parse
the same on any PC. Money is `Currency.Type` (fixed decimal). Date table steps: list every day
between the first and last month, add Month Start, Month Number, Month and Year.

## Measures (in the Transactions table)

Format: money as `RM #,0.00`, percentage as `0.0%`.

```dax
Total Spend = SUM ( Transactions[amount_rm] )

Previous Month =
IF (
    HASONEVALUE ( 'Date'[Month Start] ),
    CALCULATE ( [Total Spend], DATEADD ( 'Date'[Date], -1, MONTH ) )
)

Month-on-Month % = DIVIDE ( [Total Spend] - [Previous Month], [Previous Month] )

Budget = SUM ( Budgets[budget_rm] )

Variance = [Budget] - [Total Spend]

3-Month Average =
VAR LastDay = MAX ( 'Date'[Date] )
VAR WindowStart = EOMONTH ( LastDay, -3 ) + 1
VAR FirstDataDay = CALCULATE ( MIN ( Transactions[date] ), REMOVEFILTERS () )
VAR FirstDataMonth = EOMONTH ( FirstDataDay, -1 ) + 1
VAR Spend3 =
    CALCULATE (
        [Total Spend],
        REMOVEFILTERS ( 'Date' ),
        'Date'[Date] >= WindowStart,
        'Date'[Date] <= LastDay
    )
RETURN
    IF (
        HASONEVALUE ( 'Date'[Month Start] ) && WindowStart >= FirstDataMonth,
        DIVIDE ( Spend3, 3 )
    )
```

- **Total Spend** for a month equals the app's spend for that month
  (`expenses.forecast.monthly_spend`); `tests/test_export_powerbi.py` checks all six months.
- **Previous Month, Month-on-Month %, 3-Month Average** are blank unless exactly one month is
  in view (pick a month in the slicer); over several months "previous month" has no single
  meaning.
- **Variance** = Budget minus spend: positive means money left, negative means over budget.
- **3-Month Average** = spend in the selected month and the two before it, divided by 3;
  blank for June and July (fewer than 3 months of data). At November 2026 it equals the
  app's baseline forecast for December (mean of the last 3 full months).

Expected values for checking (from the CSVs, RM): Total Spend Jun 10,301.79, Jul 10,732.11,
Aug 10,528.28, Sep 10,419.56, Oct 10,932.86, Nov 9,820.95; 6-month total 62,735.55.
With Nov 2026 selected: Previous Month 10,932.86, Month-on-Month % -10.2%, 3-Month Average
10,391.12, Budget 10,620.00, Variance 799.05.

## Pages

| Page | Visuals |
|---|---|
| Overview | Month slicer; cards Total Spend, Previous Month, Month-on-Month %, 3-Month Average; line chart of Total Spend and 3-Month Average by Month (the slicer does not filter it, so the whole trend stays visible); bar chart of Total Spend by Category with data labels. |
| Category detail | Category slicer; line chart of Total Spend by Month; "Top merchants" table (merchant, Total Spend), sorted high to low. |
| Budget vs actual | Month slicer; table Category, Total Spend, Budget, Variance (most over budget first); bar chart of Budget and Total Spend by Category. |

For screenshots, select **Nov 2026** in the month slicer on Overview and Budget vs actual.

## If the project does not open: rebuild by hand

The files were checked before commit: the TMDL folder loads with the TMDL parser shipped with
Power BI Desktop 2.160, and every report JSON file validates against the PBIR schemas shipped
with the same version. If Desktop still reports an error:

- **Report fails, model is fine:** delete `ExpenseTracker.Report/definition/pages/<page>/visuals/<visual>`
  for the visual named in the error (or the whole `pages` folder except `pages.json`, then
  create the pages again by hand as in the table above).
- **Model fails:** build a new report and copy the logic:
  1. Get data > Text/CSV: load the four CSVs from `powerbi/data/`. In Power Query, for each:
     select all columns > Transform > Format > Trim; set types (keys Whole number, dates
     Date, `amount_rm`/`budget_rm` Fixed decimal number), using Locale English (United States).
     Rename the queries Transactions, Category, Merchant, Budgets.
  2. Optional: Manage parameters > New `DataFolder` (Text), and replace the file path in each
     Source step with `DataFolder & "fact_transactions.csv"` etc.
  3. New blank query `Date` with the M in `tables/Date.tmdl` (partition source). Close & apply.
  4. Model view: create the five relationships above (many-to-one, single direction).
     Mark Date as date table (column Date). Sort `Month` by `Month Number`. Hide key columns.
     File > Options > Current file > Data load: turn off Auto date/time.
  5. Create the six measures above in Transactions and set their formats.
  6. Build the three pages from the table above.
- Save as `ExpenseTracker.pbix` in this folder, and take screenshots into `powerbi/screenshots/`.

## Built in Power BI Desktop (2026-12-04)

Opened `ExpenseTracker.pbip` in Power BI Desktop 2.160 (Microsoft Store), refreshed, and
saved as `ExpenseTracker.pbix`. The project opened without repair: all tables loaded,
all three pages and 13 visuals rendered. With **Nov 2026** selected, the measures show the
expected values:

| Measure | Expected | Power BI |
|---|---|---|
| Total Spend | RM 9,820.95 | RM 9.82K (RM 9,820.95 on the line label) |
| Previous Month | RM 10,932.86 | RM 10.93K |
| Month-on-Month % | -10.2% | -10.2% |
| 3-Month Average | RM 10,391.12 | RM 10.39K (RM 10,391.12 on the line label) |
| Six-month total (no filter) | RM 62,735.55 | RM 62,735.55 (Top merchants total) |

The app's dashboard shows the same RM 62,735.55 total and RM 9,820.95 for November (AC34).

Screenshots: [Overview](screenshots/01-overview.jpg), [Category detail](screenshots/02-category-detail.jpg),
[Budget vs actual](screenshots/03-budget-vs-actual.jpg).

Note: the Power BI budgets (`budgets.csv`, made up, every category every month) are not the
same as the four demo budgets the app loads for Nov 2026, so the Budget vs actual page and
the app's Budgets page show different limits. Only spend totals are meant to match.
