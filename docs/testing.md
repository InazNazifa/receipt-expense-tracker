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

The confirm form itself (Confirm and Cancel buttons) is wired into `app.py` in a later step and
tested there.

### Results (issue #7, logic part)

Run 2026-12-04, branch `issue-7-ocr`, Windows 10, Python 3.12.14, pytest 9.2.0, ruff 0.17.6,
Tesseract 5.5.3 (the OCR test ran, not skipped).

```
pytest -q          180 passed in 12.26s
ruff check .       All checks passed!
```

**AC11** (`scripts/evaluate_receipts.py`): date + total correct on 16/16 clear receipts (100%,
target 80%: met) and 0/3 blurred; time per receipt mean 0.35 s, max 0.64 s (target under 10 s:
met). Full table and misses: `docs/methodology.md`.
