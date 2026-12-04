# Testing

## How to run

```
python -m pytest -q
ruff check .
```

Tests use an in-memory SQLite database (`db.connect(":memory:")`) and the committed files in
`data/sample/`. CI runs both commands on every push and pull request (`.github/workflows/ci.yml`).

## Test cases (issue #1)

| AC | Case | Test |
|---|---|---|
| AC1 | File over 5 MB rejected; exactly 5 MB accepted | `test_validate.py::test_oversize_file_rejected`, `test_file_of_exactly_5_mb_accepted` |
| AC1 | Wrong extension (`.xlsx`, `.txt`) rejected | `test_wrong_extension_rejected`, `test_importers.py::test_file_problems_give_message_and_save_nothing` |
| AC1 | Renamed binary (`.exe` bytes named `.csv`) rejected | `test_renamed_binary_rejected`, `test_file_problems_...[fake.csv]` |
| AC1 | Rejected file saves nothing (no rows, no log row) | `test_file_problems_give_message_and_save_nothing` (8 cases) |
| AC2 | Three header variants guessed: A `Date/Description/Amount`, B `Transaction Date/Details/Debit/Credit`, C `Posting Date/Narrative/Amount (RM)`; plus Malay headers | `test_guess_bank_a_headers`, `..._b_debit_credit_headers`, `..._c_headers`, `test_guess_malay_headers` |
| AC2 | Each of the three sample statements imports every row | `test_each_sample_statement_imports_every_row` (3 files) |
| AC2 | The three formats give the same sen totals as `transactions.csv` for that month | `test_three_formats_give_the_same_amounts_as_the_tidy_history` |
| AC2 | User can change the guessed mapping; debit/credit with `0.00` in the unused column | `test_user_can_override_the_guessed_mapping`, `test_debit_credit_with_zero_in_unused_column` |
| AC3 | Each bad row listed with line number and one reason | `test_bad_rows_file` |
| AC3 | rows_ok + rows_rejected = data rows (counted independently) | `test_bad_rows_file`, `test_each_sample_statement_imports_every_row`, `test_blank_lines_are_not_counted_as_data_rows` |
| AC4 | Rounding half up (`0.005` -> 1, `10.125` -> 1013) | `test_parse_amount` |
| AC4 | Thousands separators, `RM`/`MYR`, misplaced commas rejected | `test_parse_amount`, `test_parse_amount_rejects` |
| AC4 | Negatives: `-45.00`, `(45.00)`, `RM (45.00)`, `-RM45.00` all -4500 | `test_parse_amount` |
| AC4 | 99,999,999.99 accepted; 100,000,000.00 out of range | `test_parse_amount`, `test_parse_amount_rejects`, `test_bad_rows_good_values_are_parsed` |
| AC4 | Mixed dates, day-first (`03/04/2026` = 3 April); impossible dates rejected | `test_parse_date`, `test_parse_date_rejects`, `test_bad_rows_good_values_are_parsed` |
| AC5 | One import_log row with file name, time, counts, reason summary, hash | `test_import_writes_one_log_row`, `test_clean_import_logs_reason_none` |
| AC6 | Empty file, blank-lines-only file, header-only file, no date column, no amount column | `test_file_problems_give_message_and_save_nothing` |
| AC6 | Missing-column message lists the columns found; mapping to a non-existent column | `test_missing_column_message_lists_the_columns_found`, `test_mapping_to_a_column_that_does_not_exist` |
| AC31 | `CARD 4111111111111111 PAYMENT` -> `CARD ************1111 PAYMENT`; 12-digit account; spaced card; 11 digits untouched | `test_validate.py` masking tests |
| AC31 | Full number never in the database (description or merchant) | `test_card_number_is_masked_in_the_database` |
| Controls | SQL injection text stored as data; bad `source` refused by a CHECK | `test_db.py::test_merchant_text_is_stored_as_data_not_sql`, `test_bad_source_value_is_refused_by_the_database` |
| Schema | 10 categories seeded; schema re-runnable; all 5 tables; file database created | `test_db.py` |
| AC30 (logic) | `delete_all` empties user tables, keeps categories and seed rules | `test_delete_all_empties_user_tables_and_keeps_reference_data` |
| Reports | `monthly_spend` and `spend_by_category` give the expected sums, credits excluded | `test_report_queries_run` |
| Sample data | Generator reproduces the committed files byte for byte; 150+ row month; 6 months; labelled set 1,000+ rows, split by merchant, all 10 categories in hold-out | `test_sample_data.py` |
| #2 hook | `categorise` callback fills category before saving | `test_categorise_hook_runs_before_saving` |

## Latest results

Run 2026-12-04, branch `issue-1-csv-import`, Windows 10, Python 3.12.14, pytest 9.2.0,
ruff 0.17.6.

```
pytest -q          86 passed in 0.39s
ruff check .       All checks passed!
```

| File | Tests |
|---|---|
| `tests/test_validate.py` | 42 |
| `tests/test_importers.py` | 29 |
| `tests/test_db.py` | 10 |
| `tests/test_sample_data.py` | 4 |
| `tests/test_smoke.py` | 1 |

Import of the sample files (in-memory database, same machine, import only, no categorisation):

| File | Data rows | OK | Rejected | Time |
|---|---|---|---|---|
| `statement_bank_a_2026_11.csv` | 177 | 177 | 0 | 14.6 ms |
| `statement_bank_b_2026_10.csv` | 160 | 160 | 0 | 6.5 ms |
| `statement_bank_c_2026_09.csv` | 161 | 161 | 0 | 7.2 ms |
| `bad_rows.csv` | 13 | 6 | 7 | 0.5 ms |

`bad_rows.csv` reason summary: `bad date: 2; empty description: 1; non-numeric amount: 1;
amount out of range: 1; wrong number of columns: 1; missing amount: 1`.

AC7 (import **and categorise** under 60 s) is measured in issue #2, once categorisation exists.
