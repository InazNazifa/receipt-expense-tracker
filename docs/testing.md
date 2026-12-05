# Testing

## How to run

```
python -m pytest -q
ruff check .
```

Tests use an in-memory SQLite database (`db.connect(":memory:")`) and the committed files in
`data/sample/`. CI runs both commands on every push and pull request (`.github/workflows/ci.yml`).

## Latest results (full suite)

Run 2026-12-04 on branch `issue-9-uat-fixes` (from `main` at `4aba994`, with the UAT
dry-run fixes below),
Windows 10, Python 3.12.14, pytest 9.2.0, ruff 0.17.6, Streamlit 1.68.0, scikit-learn 1.9.1,
Tesseract 5.5.3 (no test skipped).

```
python -m pytest -q    260 passed in 46.08s
ruff check .           All checks passed!
```

| File | Tests | | File | Tests |
|---|---|---|---|---|
| `test_validate.py` | 42 | | `test_forecast.py` | 12 |
| `test_receipts.py` | 39 | | `test_db.py` | 10 |
| `test_importers.py` | 32 | | `test_demo.py` | 10 |
| `test_budgets.py` | 17 | | `test_model.py` | 10 |
| `test_app.py` | 17 | | `test_duplicates.py` | 9 |
| `test_categorise.py` | 16 | | `test_unusual.py` | 7 |
| `test_reports.py` | 14 | | `test_export_powerbi.py` | 6 |
| `test_export.py` | 5 | | `test_powerbi_project.py` | 4 |
| `test_sample_data.py` | 4 | | `test_no_network.py` | 3 |
| `test_evaluate_rules.py` | 2 | | `test_smoke.py` | 1 |

Most of the 46 s is Streamlit `AppTest` (each test starts the app and loads the demo data)
and the one-time scikit-learn import. Without Tesseract the OCR tests are skipped, not failed.

Headline measurements on the same day (scripts in `scripts/`, details in `docs/methodology.md`):

| Measure | Result | Target |
|---|---|---|
| AC7: November sample, 177 rows, imported and categorised with the app's default (rules + model, model loaded first) | 0.144-0.149 s (test, three runs); rules only 0.06 s | under 60 s: met |
| AC14: rules only, 360 hold-out rows | 99/360 = 27.5% | 85%: **missed**, published |
| AC15: rules -> model -> Other, same rows | 122/360 = 33.9% (model only 25.8%) | beat rules: met; 85%: missed |
| AC11: date + total on clear sample receipts | 16/16 = 100%; blurred 0/3 | 80%: met |
| AC11: time per receipt | mean 0.35 s, max 0.61 s | under 10 s: met |
| AC34: Power BI Total Spend vs app | equal for all 6 months, RM 62,735.55 in total | equal: met |

Demo figures checked by hand (current `main`, model on): total spend RM 62,735.55; November
RM 9,820.95 vs October RM 10,932.86 (-RM 1,111.91, -10.2%); top category (excluding Other)
Food RM 9,455.49; 242 of 1,027 rows need review; 111 rows categorised by the model;
0 rows flagged unusual; forecast for December RM 10,391.12 (range RM 9,820.95 to
RM 10,932.86).

## Acceptance criteria and evidence

Every AC in `docs/requirements.md`, with the test or document that shows it. Test files are
in `tests/`. The per-issue tables further down give every case.

| AC | What | Evidence |
|---|---|---|
| AC1 | CSV only, 5 MB max, binary refused, nothing saved | `test_validate.py::test_oversize_file_rejected`, `test_wrong_extension_rejected`, `test_renamed_binary_rejected`; `test_importers.py::test_file_problems_give_message_and_save_nothing` |
| AC2 | Column mapping guessed and changeable; 3 header styles | `test_importers.py::test_guess_bank_a_headers` (and `_b_`, `_c_`, Malay), `test_each_sample_statement_imports_every_row`, `test_user_can_override_the_guessed_mapping`; `test_app.py::test_import_a_sample_file_from_the_upload_page` |
| AC3 | Rejected rows listed with line and reason (with the bad value, masked); none dropped | `test_importers.py::test_bad_rows_file`, `test_blank_lines_are_not_counted_as_data_rows`, `test_bad_value_in_a_reason_is_masked_and_cut_short`, `test_empty_looking_amounts_give_one_reason`, `test_debit_credit_reasons_name_the_column` |
| AC4 | Integer sen, rounding, negatives, day-first dates | `test_validate.py::test_parse_amount`, `test_parse_amount_rejects`, `test_parse_date`, `test_parse_date_rejects` |
| AC5 | One import_log row per import, shown in the app | `test_importers.py::test_import_writes_one_log_row`; `test_app.py::test_import_a_sample_file_from_the_upload_page` |
| AC6 | Empty, header-only, missing column: message, no crash | `test_importers.py::test_file_problems_give_message_and_save_nothing`, `test_missing_column_message_lists_the_columns_found` |
| AC7 | 150+ row month in under 60 s | `test_categorise.py::test_sample_month_imported_and_categorised_in_under_60_seconds` (app default: rules + model; asserts the model categorised some rows) |
| AC8 | jpg/png/pdf, 5 MB, PDF text vs OCR, bad files refused | `test_receipts.py::test_png_and_pdf_are_accepted`, `test_bad_uploads_give_a_message`, `test_pdf_text_layer_is_read_without_ocr`, `test_ocr_reads_a_clear_sample_receipt`; `test_app.py::test_upload_page_offers_sample_receipts` |
| AC9 | Total / date / merchant rules; blanks when not found | `test_receipts.py::test_total_*`, `test_jumlah_*`, `test_no_total_word_gives_none`, `test_first_of_two_dates_is_used`, `test_merchant_*`; `test_app.py::test_sample_receipt_prefills_the_form`; blurred: `scripts/evaluate_receipts.py` |
| AC10 | Confirm before save; cancel saves nothing; file not kept | `test_receipts.py::test_extract_text_writes_nothing_to_disk`, `test_reading_and_parsing_alone_save_nothing`; `test_app.py::test_cancel_saves_nothing_and_forgets_the_draft`, `test_confirm_saves_one_receipt_row` |
| AC11 | 80% date + total on clear receipts, under 10 s | `scripts/evaluate_receipts.py`, `docs/methodology.md` "Receipt reading"; labels: `test_receipts.py::test_sample_labels_cover_the_required_cases` |
| AC12 | Every row has category, confidence, source | `test_categorise.py::test_every_imported_row_has_a_category` |
| AC13 | User rule > keyword > (model) > Other + review | `test_categorise.py::test_user_rule_beats_keyword_rule`, `test_unknown_merchant_is_other_and_flagged_for_review`; `test_model.py::test_order_user_rule_then_keyword_then_model_then_other` |
| AC14 | Rules-only accuracy on unseen merchants, published | `scripts/evaluate_rules.py`, `docs/methodology.md` (27.5%); `test_evaluate_rules.py`, `test_categorise.py::test_seed_rules_never_use_a_holdout_merchant_name` |
| AC15 | Model vs rules, threshold, confusion matrix | `scripts/train.py`, `scripts/evaluate_model.py`, `docs/methodology.md` "Model (AC15)"; `test_model.py` (10 tests incl. `test_methodology_shows_the_measured_model_figures`, `test_import_uses_the_model_by_default`) |
| AC16 | Category correction persists, source user, 1.0 | `test_categorise.py::test_correction_sets_user_category_and_persists`, `test_bad_correction_gives_message_and_changes_nothing`; `test_reports.py::test_changed_categories` |
| AC17 | Correction used for the next import | `test_categorise.py::test_correction_is_used_for_the_next_import`, `test_correcting_again_updates_the_rule` |
| AC18 | Duplicates flagged, never deleted; keep/remove | `test_duplicates.py` (10 tests), `test_app.py::test_remove_all_duplicates_needs_a_tick`; `test_reports.py::test_flags_are_words` |
| AC19 | Same file warned before re-import | `test_duplicates.py::test_previous_import_of_the_same_file_is_found`, `test_reimporting_anyway_flags_every_row` |
| AC20 | Budget limit in RM, bad input refused, status in text | `test_budgets.py::test_parse_limit`, `test_bad_limit_gives_message`, `test_status_under_limit`; `test_app.py::test_budget_form_rejects_zero` |
| AC21 | "Over budget by RM x.xx" only when strictly over | `test_budgets.py::test_exactly_at_limit_does_not_warn`, `test_over_limit_warns_in_words`; `test_app.py::test_budget_page_shows_over_budget_message` |
| AC22 | Forecast: not enough data under 3 months; baseline + range | `test_forecast.py::test_fewer_than_3_months_gives_no_number`, `test_three_months_gives_baseline_and_min_max_range`; `test_reports.py::test_forecast_text` |
| AC23 | SES only with 12+ months and only if it wins | `test_forecast.py::test_ses_is_used_when_it_beats_the_baseline_24_months`, `test_baseline_is_kept_when_ses_does_not_beat_it_24_months`, `test_ses_not_tried_with_11_months`; comparison in `docs/methodology.md` |
| AC24 | Unusual spend: median/MAD, 10+ entries, reason in words | `test_unusual.py` (7 tests incl. `test_clear_outlier_flagged_with_reason_in_words`, `test_other_category_is_never_flagged`) |
| AC25 | Export: every field, filters respected, sen round-trip | `test_export.py::test_every_field_is_exported`, `test_amounts_round_trip_to_the_same_sen`, `test_row_count_matches_rows_given`; `test_reports.py::test_table_dashboard_and_export_agree` |
| AC26 | Formula escaping in text fields only | `test_export.py::test_formula_text_is_escaped_numbers_are_not`, `test_escape_formula_tab_and_carriage_return` |
| AC27 | Dashboard total, change, top category, empty message | `test_reports.py::test_summary_matches_an_independent_sum`, `test_no_previous_month_gives_no_change`; `test_app.py::test_dashboard_shows_figures_and_forecast`, `test_delete_all_needs_the_typed_word` (empty message) |
| AC28 | Trend, category breakdown, top 5 with labels or tables | `test_reports.py::test_charts_tables` |
| AC29 | Filters agree across table, dashboard, export | `test_reports.py::test_table_dashboard_and_export_agree`, `test_empty_filter_result_is_empty_not_an_error`, `test_filter_includes_both_end_dates` |
| AC30 | Delete all my data with confirmation | `test_app.py::test_delete_all_needs_the_typed_word`; `test_db.py::test_delete_all_empties_user_tables_and_keeps_reference_data` |
| AC31 | 12+ digit runs masked to last 4 before saving | `test_validate.py` masking tests; `test_importers.py::test_card_number_is_masked_in_the_database`; receipts: `test_receipts.py::test_saved_receipt_*` |
| AC32 | Demo mode: sample per session, notice; local file | `test_demo.py` (10 tests); `test_app.py::test_upload_page_shows_sample_notice` |
| AC33 | About page; no outbound network calls | `test_no_network.py` (3 tests); `test_app.py::test_every_page_renders_in_demo_mode[About]` renders the page; its wording (privacy, MYR only, no handwriting, made-up data) checked by reading `app.py` `page_about` |
| AC34 | Power BI report, measures, totals equal the app | `test_export_powerbi.py::test_fact_month_totals_equal_app_monthly_spend` and 5 more; `test_powerbi_project.py` (pages, fields, measures, M queries); Desktop check in `powerbi/README.md` "Built in Power BI Desktop" (Nov 2026 Total Spend RM 9,820.95, six months RM 62,735.55) |

User acceptance by a real person: `docs/uat.md` (not yet run).

## Test cases (issue #9, UAT dry-run fixes)

| Fix | Case | Test |
|---|---|---|
| 1 | File just over 5 MB says "over the 5 MB limit (5.00 MB)"; 6 MB says 6.00 MB; receipts use the same message | `test_validate.py::test_oversize_file_rejected`, `test_receipts.py::test_bad_uploads_give_a_message` |
| 2 | Each `bad_rows.csv` row has a short kind (for the log summary) and a detailed reason naming the value; summary still `bad date: 2; ...` | `test_importers.py::test_bad_rows_file`, `test_import_writes_one_log_row` |
| 2 | Card number in a bad date is masked in the reason; long values cut to 40 characters | `test_bad_value_in_a_reason_is_masked_and_cut_short` |
| 2 | Empty, `()` and `RM` amounts all give "missing amount" / "amount is empty"; debit/credit reasons name the column | `test_empty_looking_amounts_give_one_reason`, `test_debit_credit_reasons_name_the_column` |
| 3 | Demo import log names the history "Demo sample history (loaded at start)" | `test_demo.py::test_demo_database_has_the_sample_and_budgets`, `test_app.py::test_demo_sample_month_explains_why_every_row_is_a_duplicate` |
| 4 | Importing a sample month in demo explains why every row is a possible duplicate | `test_app.py::test_demo_sample_month_explains_why_every_row_is_a_duplicate` |
| 5 | Receipt message says "Saved spending of RM 44.79" and the table value -RM 44.79 | `test_app.py::test_confirm_saves_one_receipt_row` |
| 6 | About page states rules 27.5%, rules + model 33.9%, unsure rows go to review | `test_app.py::test_every_page_renders_in_demo_mode[About]` (renders); wording checked by reading `page_about` |
| 7 | AC7 timed on the app's default path (rules + model, model loaded before timing) | `test_categorise.py::test_sample_month_imported_and_categorised_in_under_60_seconds` |

## Historical per-issue runs

The sections below were written when each issue was built. Their "Results" blocks are the
runs on that issue's branch at the time, so their test counts (104 to 246) are smaller than
the full suite above and are kept only as a record.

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
| AC18 | Remove all: deletes only the flagged rows among the ids given, skips unflagged or unknown ids | `test_remove_all_removes_only_flagged_rows` |
| AC18 | Remove all on the Transactions page is disabled until the tick; after it, "Removed 177 possible duplicate rows." and none left | `test_app.py::test_remove_all_duplicates_needs_a_tick` |
| AC19 | Earlier import of the same file found by hash; a different file is not | `test_previous_import_of_the_same_file_is_found` |
| AC18 + AC19 | Re-importing anyway flags every repeated row | `test_reimporting_anyway_flags_every_row` |
| AC30 (logic) | `delete_all` removes user rules, keeps all seed rules | `test_db.py::test_delete_all_empties_user_tables_and_keeps_reference_data` (updated) |

### Results (issues #1 and #2, historical)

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

### Results (issue #5, forecast and unusual spend, historical)

Run 2026-12-04, branch `issue-5-forecast`, Windows 10, Python 3.12.14.

```
pytest -q          104 passed in 3.57s
ruff check .       All checks passed!
```

| File | Tests |
|---|---|
| `tests/test_forecast.py` | 12 |
| `tests/test_unusual.py` | 6 |

## Test cases (issues #3 and #4, the app)

| AC | Case | Test |
|---|---|---|
| AC2, AC3, AC5 | On the Upload page, importing `bad_rows.csv` reports "6 rows saved, 7 rejected" and shows the rejected rows and the import log | `test_app.py::test_import_a_sample_file_from_the_upload_page` |
| AC16 | Edited category in the table is found and passed to `correct_category` (which is tested in `test_categorise.py`) | `test_reports.py::test_changed_categories` |
| AC18, AC13 | Possible duplicate and needs review shown as words in the table | `test_reports.py::test_flags_are_words` |
| AC20 | `500`, `RM 1,250.50`, `0.01` parsed to sen; `0`, `0.00`, `-5`, `abc`, empty, `1,00` refused with a message | `test_budgets.py::test_parse_limit`, `test_bad_limit_gives_message` |
| AC20 | Limit stored in sen, replaced by a second save; bad category or month refused | `test_limit_is_stored_in_sen_and_replaced`, `test_bad_category_or_month_refused` |
| AC20 | Spent, remaining and percent as text; credits not counted | `test_status_under_limit` |
| AC21 | Exactly at the limit: no warning; RM 0.01 over: "Over budget by RM 0.01" | `test_exactly_at_limit_does_not_warn`, `test_over_limit_warns_in_words` |
| AC20, AC21 | Budgets page: zero limit gives the message; demo shows an "Over budget by RM" message | `test_app.py::test_budget_form_rejects_zero`, `test_budget_page_shows_over_budget_message` |
| AC22 | Forecast sentence: "Not enough data" with no number, or baseline with range in RM | `test_reports.py::test_forecast_text`, `test_app.py::test_dashboard_shows_figures_and_forecast` |
| AC24 | Unusual flag added on load, before filters; Other is never checked | `test_reports.py::test_load_transactions_has_names_and_flags`, `test_unusual.py::test_other_category_is_never_flagged` |
| AC25 | Export has every field in a fixed order; RM and sen columns | `test_export.py::test_every_field_is_exported` |
| AC25 | Amounts (`-0.01` to `±99,999,999.99`) read back to the same sen | `test_amounts_round_trip_to_the_same_sen` |
| AC25 | Export row count equals the rows given | `test_row_count_matches_rows_given` |
| AC26 | `=HYPERLINK("http://x","y")`, `+...`, `@...`, `-...` escaped with `'` in merchant and description; plain text and negative amounts unchanged; tab and carriage return also escaped | `test_formula_text_is_escaped_numbers_are_not`, `test_escape_formula_tab_and_carriage_return` |
| AC27 | Total, latest month, previous month, change in RM and %, top category equal a sum worked out by hand; no previous month gives no change | `test_reports.py::test_summary_matches_an_independent_sum`, `test_no_previous_month_gives_no_change` |
| AC27 | Dashboard metrics present in demo mode | `test_app.py::test_dashboard_shows_figures_and_forecast` |
| AC28 | Monthly trend, category breakdown (shares add to 100%), top merchants, each with an RM label column | `test_reports.py::test_charts_tables` |
| AC29 | One filter (date range + category) gives the same rows and the same spend in table, dashboard and export; empty result is empty, not an error; both end dates included | `test_table_dashboard_and_export_agree`, `test_empty_filter_result_is_empty_not_an_error`, `test_filter_includes_both_end_dates`, `test_filter_by_date_and_category` |
| AC30 | Delete button disabled until DELETE is typed; afterwards the app shows "No data yet..." | `test_app.py::test_delete_all_needs_the_typed_word` |
| AC32 | Demo-mode rule for each combination of `DEMO_MODE` and `EXPENSES_DB_PATH`; demo database has all 1,027 sample rows, one import log row, the four budgets (one over); two demo sessions are separate; local mode creates the file | `test_demo.py` |
| AC32 | "Use sample files only" on the Upload page in demo mode | `test_app.py::test_upload_page_shows_sample_notice` |
| AC33 | No networking module imported in `app.py` or `src/`; the check itself catches `urllib`/`http`; usage statistics off | `test_no_network.py` |
| Screens | Each of the 5 pages renders with no exception in demo mode | `test_app.py::test_every_page_renders_in_demo_mode` (5) |

### Results (issues #3 and #4, historical)

Run 2026-12-04, branch `issue-3-app`, Windows 10, Python 3.12.14, pytest 9.2.0, ruff 0.17.6,
Streamlit 1.68.0.

```
pytest -q          191 passed in 27s
ruff check .       All checks passed!
```

| File | Tests |
|---|---|
| `tests/test_app.py` | 11 |
| `tests/test_budgets.py` | 17 |
| `tests/test_reports.py` | 13 |
| `tests/test_demo.py` | 10 |
| `tests/test_export.py` | 5 |
| `tests/test_no_network.py` | 3 |
| `tests/test_unusual.py` | 7 (1 new) |

The `AppTest` tests take most of the 27 s: each starts the app and loads the demo data.

**Demo figures checked by hand:** total spend in `transactions.csv` (pandas, negative
`amount_sen` only) = 6,273,555 sen; November 2026 = 982,095 sen. The app's dashboard over the
same rows: total RM 62,735.55, November RM 9,820.95 vs October RM 10,932.86 (-RM 1,111.91,
-10.2%). Same numbers. At the time the top category in the demo was **Other** (RM 21,186.46
rules-only); since then the top category leaves Other out, so the demo shows **Food
RM 9,455.49** (Other is RM 16,935.36 with the model on, 242 of 1,027 rows needing review). Forecast for December 2026: about
RM 10,391.12, range RM 9,820.95 to RM 10,932.86 (same as `docs/methodology.md`).

**Headless start:** `python -m streamlit run app.py --server.headless true` started with no
errors or warnings in the log; `/_stcore/health` answered `ok`.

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

### Results (issue #5, categorisation model, historical)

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

## Test cases (issue #7, receipt reading, logic part)

`tests/test_receipts.py` (39 tests):

| AC | What is checked | Test |
|---|---|---|
| AC8 | `.png` and `.pdf` accepted; `.gif`, empty, over 5 MB, a renamed program (`MZ...`) as `.png`, a PNG named `.jpg`, a cut-off PNG and a fake PDF each give a message | `test_png_and_pdf_are_accepted`, `test_bad_uploads_give_a_message` |
| AC8 | A PDF with a text layer is read by pdfplumber and OCR is never called | `test_pdf_text_layer_is_read_without_ocr` |
| AC8 | OCR reads merchant, date and total of a clear sample PNG (skipped if Tesseract is missing) | `test_ocr_reads_a_clear_sample_receipt` |
| AC9 | Subtotal, SST, cash and change ignored; JUMLAH vs JUMLAH KECIL, TUNAI, BAKI; GRAND TOTAL after rounding; amount on next line; no total -> None; `TOTAL ITEMS: 3` is not money | `test_total_*`, `test_jumlah_*`, `test_grand_total_*`, `test_no_total_word_gives_none` |
| AC9 | First of two dates; seven date layouts read day first; impossible date skipped | `test_first_of_two_dates_is_used`, `test_date_formats`, `test_impossible_date_*` |
| AC9 | Merchant skips TAX INVOICE and digit/symbol lines; nothing found -> all None | `test_merchant_*`, `test_nothing_found_*` |
| AC9 | Blurred images: measured, not unit-tested (results below) | `scripts/evaluate_receipts.py` |
| AC10 | Reading writes no file; reading and parsing save nothing | `test_extract_text_writes_nothing_to_disk`, `test_reading_and_parsing_alone_save_nothing` |
| AC10 | Confirmed receipt saved once with source `receipt`, negative amount, a category; card number masked; same receipt twice is flagged; bad form values give a message and save nothing | `test_confirmed_receipt_*`, `test_saved_receipt_*`, `test_bad_confirm_form_values_*` |
| AC11 | Labels cover subtotal vs total, no total, two dates, JUMLAH, blurred; all files exist; folder under 2 MB | `test_sample_labels_cover_the_required_cases` |

The confirm form in `app.py` is tested with Streamlit's `AppTest` in `tests/test_app.py`
(demo mode; the four OCR tests are skipped if Tesseract is missing):

| AC | What is checked | Test |
|---|---|---|
| AC8 | The Upload page offers the sample receipts | `test_upload_page_offers_sample_receipts` |
| AC8, AC9 | Reading `r01_kedai_runcit.png` pre-fills Merchant `KEDAI RUNCIT SRI MURNI`, Date 2026-11-03, Total `44.79` | `test_sample_receipt_prefills_the_form` |
| AC10 | Cancel: row count unchanged, draft removed from `session_state`, "Nothing was saved" shown | `test_cancel_saves_nothing_and_forgets_the_draft` |
| AC10 | Confirm and save: exactly one new row, `source = 'receipt'`, amount -4479 sen, draft removed, message names the category | `test_confirm_saves_one_receipt_row` |
| AC9, AC10 | Receipt with no total: Total field blank; confirming without filling it shows "Please enter the total." and saves nothing | `test_confirm_with_a_blank_total_shows_an_error_and_saves_nothing` |

### Results (issue #7, logic part, historical)

Run 2026-12-04, branch `issue-7-ocr`, Windows 10, Python 3.12.14, pytest 9.2.0, ruff 0.17.6,
Tesseract 5.5.3 (the OCR test ran, not skipped).

```
pytest -q          180 passed in 12.26s
ruff check .       All checks passed!
```

**AC11** (`scripts/evaluate_receipts.py`): date + total correct on 16/16 clear receipts (100%,
target 80%: met) and 0/3 blurred; time per receipt mean 0.35 s, max 0.64 s (target under 10 s:
met). Full table and misses: `docs/methodology.md`.

### Results (issue #7, confirm form, after merging main, historical)

Run 2026-12-04, branch `issue-7-ocr` with `origin/main` merged, Windows 10, Python 3.12.14,
pytest 9.2.0, ruff 0.17.6, Tesseract 5.5.3 (no test skipped).

```
pytest -q          246 passed in 41.36s
ruff check .       All checks passed!
```

The four receipt `AppTest` tests take 1.6-2.1 s each (one OCR run plus app reruns).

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

### Results (issue #6, Power BI report, historical)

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

### Power BI Desktop check (AC34, 2026-12-04)

`powerbi/ExpenseTracker.pbip` opened and refreshed in Power BI Desktop 2.160 without repair;
saved as `powerbi/ExpenseTracker.pbix`. Nov 2026: Total Spend RM 9,820.95, Previous Month
RM 10,932.86, Month-on-Month -10.2%, 3-Month Average RM 10,391.12; six-month total
RM 62,735.55, equal to the app's dashboard. Screenshots in `powerbi/screenshots/`.
