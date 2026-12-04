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

## Test cases (issue #2)

| AC | Case | Test |
|---|---|---|
| AC7 | November sample (177 rows) imported and categorised under 60 s; time printed | `test_categorise.py::test_sample_month_imported_and_categorised_in_under_60_seconds` |
| AC12 | After importing the sample, every row has category 1-10, confidence 0-1, source rule/model/user; review rows are Other | `test_every_imported_row_has_a_category` |
| AC13 | Keyword rule gives category, 0.9, `rule`; unknown merchant gives Other, 0.0, flagged for review; user rule beats keyword rule | `test_keyword_rule_gives_category_with_confidence_0_9`, `test_unknown_merchant_is_other_and_flagged_for_review`, `test_user_rule_beats_keyword_rule` |
| AC13 | Whole-word matching (`rest` not in `interest`, `pasar` not in `pasaraya`); longest pattern wins | `test_whole_word_matching`, `test_longer_keyword_wins_over_shorter` |
| AC13 | Model slot is used only when no rule matches | `test_model_slot_runs_only_when_no_rule_matches` |
| AC14 | Precision/recall/accuracy on a hand-worked example; the measured hold-out figure appears in `methodology.md`; no keyword is a hold-out merchant name | `test_evaluate_rules.py` (2), `test_seed_rules_never_use_a_holdout_merchant_name` |
| AC16 | Correction sets category, confidence 1.0, source `user`, clears review, is committed | `test_correction_sets_user_category_and_persists` |
| AC16 | Unknown category, empty category, unknown id: `ValueError`, nothing changed | `test_bad_correction_gives_message_and_changes_nothing` (3 cases) |
| AC17 | Correct one merchant, import a second file (with a `REF` number and a bank prefix): user's category wins over the keyword rule | `test_correction_is_used_for_the_next_import` |
| AC17 | Correcting again updates the same user rule; `REF` number dropped from the pattern | `test_correcting_again_updates_the_rule`, `test_rule_pattern_drops_reference_number` |
| AC18 | Same date + amount + merchant (case and spaces ignored) in a later file, or twice in one file, is flagged; nothing deleted | `test_duplicates.py::test_same_date_amount_merchant_in_a_later_file_is_flagged`, `test_repeat_within_one_file_is_flagged` |
| AC18 | Different day, amount or merchant: not flagged | `test_near_misses_are_not_flagged` (3 cases) |
| AC18 | Keep clears the flag; remove deletes only flagged rows | `test_user_keeps_a_flagged_row`, `test_user_removes_a_flagged_row_only` |
| AC19 | Earlier import of the same file found by hash; a different file is not | `test_previous_import_of_the_same_file_is_found` |
| AC18 + AC19 | Re-importing anyway flags every repeated row | `test_reimporting_anyway_flags_every_row` |
| AC30 (logic) | `delete_all` removes user rules, keeps all seed rules | `test_db.py::test_delete_all_empties_user_tables_and_keeps_reference_data` (updated) |

## Latest results

Run 2026-12-04, branch `issue-2-categorise`, Windows 10, Python 3.12.14, pytest 9.2.0,
ruff 0.17.6.

```
pytest -q          113 passed in 1.17s
ruff check .       All checks passed!
```

| File | Tests |
|---|---|
| `tests/test_validate.py` | 42 |
| `tests/test_importers.py` | 29 |
| `tests/test_categorise.py` | 16 |
| `tests/test_db.py` | 10 |
| `tests/test_duplicates.py` | 9 |
| `tests/test_sample_data.py` | 4 |
| `tests/test_evaluate_rules.py` | 2 |
| `tests/test_smoke.py` | 1 |

**AC7:** `statement_bank_a_2026_11.csv`, 177 rows, imported **and categorised** in 0.060-0.062 s
(three runs, in-memory database). Target under 60 s: met. After this import 68 of 177 rows are
Other with `needs_review`, and 0 are flagged as duplicates.

**AC14:** rules only, hold-out merchants: 99/360 = 27.5% (target 85%: missed). Training
merchants: 669/705 = 94.9%. Per-category figures in `docs/methodology.md`.

Issue #1 import timings (import only, no categorisation), kept for reference:

| File | Data rows | OK | Rejected | Time |
|---|---|---|---|---|
| `statement_bank_a_2026_11.csv` | 177 | 177 | 0 | 14.6 ms |
| `statement_bank_b_2026_10.csv` | 160 | 160 | 0 | 6.5 ms |
| `statement_bank_c_2026_09.csv` | 161 | 161 | 0 | 7.2 ms |
| `bad_rows.csv` | 13 | 6 | 7 | 0.5 ms |

`bad_rows.csv` reason summary: `bad date: 2; empty description: 1; non-numeric amount: 1;
amount out of range: 1; wrong number of columns: 1; missing amount: 1`.

## Test cases (issue #5, forecast and unusual spend)

| AC | Case | Test |
|---|---|---|
| AC22 | 0, 1, 2 full months: "not enough data", no number | `test_forecast.py::test_fewer_than_3_months_gives_no_number` (3 cases) |
| AC22 | 3 full months: baseline = mean, range = min-max of the 3 | `test_three_months_gives_baseline_and_min_max_range` |
| AC22 | Only the last 3 months are averaged | `test_last_three_months_only_are_averaged` |
| AC22 | Credits excluded; current partial month excluded; empty calendar month not counted | `test_credits_are_excluded`, `test_current_partial_month_is_excluded`, `test_month_without_transactions_is_not_a_full_month` |
| AC23 | 24 months, rising series: SES beats the baseline on held-back MAE and is used | `test_ses_is_used_when_it_beats_the_baseline_24_months` |
| AC23 | 24 months, repeating 3-month cycle: SES loses, baseline kept | `test_baseline_is_kept_when_ses_does_not_beat_it_24_months` |
| AC23 | SES not tried below 12 months (3 and 11 months) | `test_three_months_...`, `test_ses_not_tried_with_11_months` |
| AC23 | SES arithmetic checked by hand | `test_ses_forecast_by_hand` |
| AC24 | Fewer than 10 earlier entries never flagged (direct and in a series) | `test_unusual.py::test_fewer_than_10_past_entries_never_flagged`, `test_outlier_before_10_entries_is_not_flagged` |
| AC24 | Clear outlier flagged with the reason in words | `test_clear_outlier_flagged_with_reason_in_words` |
| AC24 | Normal and low amounts not flagged | `test_normal_amounts_not_flagged` |
| AC24 | MAD = 0: no crash, ratio rule (3x median) | `test_mad_zero_does_not_crash_and_uses_ratio_rule` |
| AC24 | Only earlier rows of the same category count; credits never flagged | `test_flag_unusual_uses_earlier_rows_of_the_same_category_only` |

Real outputs on the sample data and the 24-month MAE comparison: `docs/methodology.md`.

### Results (issue #5, forecast and unusual spend)

Run 2026-12-04, branch `issue-5-forecast`, Windows 10, Python 3.12.14.

```
pytest -q          104 passed in 3.57s
ruff check .       All checks passed!
```

| File | Tests |
|---|---|
| `tests/test_forecast.py` | 12 |
| `tests/test_unusual.py` | 6 |

## Test cases (issue #5, categorisation model AC15)

| AC | Case | Test |
|---|---|---|
| AC15 | Pipeline trains on a tiny made-up set (6 merchants, grouped 3-fold CV) and predicts seen spellings | `test_model.py::test_model_trains_on_a_tiny_dataset` |
| AC15 | Below the threshold the model returns None; above it a category and confidence | `test_guess_below_threshold_is_none`, `test_as_model_returns_category_id_or_none` |
| AC15 | Threshold rule worked by hand: lowest candidate with >= 50% right, "never" if none | `test_threshold_is_lowest_with_enough_right_guesses` |
| AC15 | Save/load round trip; `load_model` with a missing file gives None | `test_save_and_load_round_trip`, `test_load_model_missing_file_gives_none` |
| AC13 + AC15 | With the shipped model: user rule > keyword rule > model > Other + review | `test_order_user_rule_then_keyword_then_model_then_other` |
| AC15 | `import_csv` uses the model by default (merchant with no keyword gets source `model`) | `test_import_uses_the_model_by_default` |
| AC15 | Evaluation report on a small fixture: accuracy, coverage, auto accuracy, confusion matrix | `test_report_on_a_small_fixture` |
| AC15 | The measured (a), (b), (c) figures appear in `docs/methodology.md` | `test_methodology_shows_the_measured_model_figures` |

Existing tests were unchanged: the ones that expect Other for `ZQX HOLDINGS` still pass with the
model on (its confidence there is 0.16, below the threshold).

### Results (issue #5, categorisation model)

Run 2026-12-04, branch `issue-5-model`, Windows 10, Python 3.12.14, pytest 9.2.0, ruff 0.17.6.

```
pytest -q          141 passed in 11.22s
ruff check .       All checks passed!
```

`tests/test_model.py`: 10 tests; each runs in under 0.4 s. Most of the suite's wall time is the
one-time import of scikit-learn (about 8.8 s on this laptop, measured with `time.perf_counter`),
which every test run and every app start pays once; loading the model file itself takes 0.01 s.

**AC7 with the model on:** `statement_bank_a_2026_11.csv`, 177 rows, imported and categorised
in 0.111-0.124 s (three runs, model already loaded). Target under 60 s: met. 46 of 177 rows need
review (68 with rules only); 22 rows categorised by the model.

**AC15** (hold-out merchants, 360 rows): rules only 99/360 = 27.5%; model only 93/360 = 25.8%;
rules -> model -> Other 122/360 = 33.9%, coverage 28.9%, accuracy of auto-categorised rows
88.5%. Threshold 0.30. Full tables: `docs/methodology.md`.

## Test cases (issue #6, Power BI report AC34)

| AC | Case | Test |
|---|---|---|
| AC34 | Total Spend per month in the Power BI fact table equals the app's `monthly_spend` on `transactions.csv`, all 6 months, to the sen | `test_export_powerbi.py::test_fact_month_totals_equal_app_monthly_spend` |
| AC34 | Export is deterministic: re-running the script gives byte-identical committed CSVs | `test_script_reproduces_committed_files` |
| AC34 | Fact holds debits only, as positive amounts; `txn_id` unique | `test_fact_is_positive_spend_only` |
| AC34 | Every fact and budget key joins to a dimension; dimension keys unique | `test_every_key_joins_to_a_dimension` |
| AC34 | Category keys equal the database's category ids | `test_category_keys_match_database_ids` |
| AC34 | Budgets: 10 categories x 6 months, no duplicates | `test_budgets_cover_every_category_every_month` |
| AC34 | Report has pages Overview, Category detail, Budget vs actual | `test_powerbi_project.py::test_report_has_the_three_pages` |
| AC34 | Every column or measure a visual uses exists in the TMDL model | `test_every_visual_field_exists_in_the_model` |
| AC34 | The six required measures exist | `test_model_has_the_required_measures` |
| AC34 | The M queries read exactly the four exported CSVs | `test_m_queries_read_the_exported_csvs` |

### Results (issue #6, Power BI report)

Run 2026-12-04, branch `issue-6-powerbi`, Windows 10, Python 3.12.14, pytest 9.2.0, ruff 0.17.6.

```
pytest -q          151 passed in 5.44s
ruff check .       All checks passed!
```

Checks done once before commit, outside pytest (they need Power BI Desktop's own files):

- **TMDL:** `powerbi/ExpenseTracker.SemanticModel/definition` loaded without error with
  `TmdlSerializer.DeserializeDatabaseFromFolder` from `Microsoft.PowerBI.Tabular.dll` in
  Power BI Desktop 2.160.1151.0: compatibility level 1567, 5 tables, 6 measures,
  5 relationships (all many-to-one, single direction, active), Date marked as date table.
- **PBIR:** all 19 JSON files under `ExpenseTracker.Report/definition` validate against the
  JSON schemas bundled with the same Desktop version (report 3.4.0, page 2.1.0,
  visualContainer 2.15.0, pagesMetadata 1.1.0, versionMetadata 1.0.0): 0 errors.
- Not yet checked: opening the project in Desktop, refreshing (runs the M queries) and the
  DAX results. Expected values to compare are in `powerbi/README.md`.
