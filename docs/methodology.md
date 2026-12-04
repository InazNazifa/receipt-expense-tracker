# Methodology

Sections: categorisation and corrections (issue #2), rules accuracy (AC14), the
categorisation model (AC15), duplicates, speed (AC7), receipt reading (issue #7, AC9, AC11),
forecast and unusual spend (issue #5). All figures were measured on made-up data on
2026-12-04 and are re-measured whenever rules, model or data change
(`docs/maintenance.md`). Assumptions are listed in `docs/requirements.md` section 7; the
main ones used here are day-first dates (6), spend = debits only (7), "full month" (8),
the duplicate key (9) and fixed rule confidences (10).

## Categorisation (AC12, AC13)

Code: `src/expenses/categorise.py`. Every transaction gets one of the 10 fixed categories, a
confidence from 0 to 1 and a `category_source`. The first step that matches wins:

| Step | Matches when | Category | Confidence | Source | Needs review |
|---|---|---|---|---|---|
| 1. User rule | a pattern saved from the user's own correction appears in the merchant | the user's | 1.0 | `user` | no |
| 2. Keyword rule | a built-in keyword appears in the merchant | the keyword's | 0.9 | `rule` | no |
| 3. Model | its confidence is at least the threshold (0.30), see "Model (AC15)" | the model's | its probability | `model` | no |
| 4. Nothing matched | | Other | 0.0 | `rule` | yes |

**Matching.** Merchant text and patterns are case-folded and spaces collapsed. A pattern
matches only as whole words: `rest` matches `REST SELERA KAMPUNG` but not `INTEREST`, and
`pasar` does not match `PASARAYA`. When several patterns match, the longest wins, so a phrase
such as `stesen minyak` beats a single word.

**Why a saved user rule gives source `user`, not `rule`.** The requirements allow `rule`,
`model` or `user`. A user rule is the user's own decision carried forward, so it is labelled
`user` with confidence 1.0, the same as the correction itself. `rule` means the built-in
keyword list. This keeps "who decided this category" honest in the data.

**Confidence 0.0 for "Other".** Nothing matched, so there is no evidence for any category; the
row is marked `needs_review` so the user categorises it.

**Built-in keywords** live in one place: the `INSERT` into `merchant_rules` (created_by
`seed`) at the end of `sql/schema.sql`. There are 90 patterns across all 10 categories.

## Corrections (AC16, AC17)

`correct_category(conn, txn_id, category)` sets the row's category, confidence 1.0, source
`user`, clears `needs_review`, and creates (or updates) a `user` rule for the merchant, in one
database transaction. The rule pattern is the merchant, case-folded, without a trailing bank
reference (`... REF123456`), because that number changes on every statement line. Because user
rules are checked first and match as whole words, the next import of that merchant gets the
user's category even with a bank prefix (`POS PURCHASE ...`) and even if a keyword disagrees.
Already saved rows of the same merchant are not changed; only new imports use the rule.

## Rules accuracy on unseen merchants (AC14)

**Data.** `data/sample/categorisation_labelled.csv` (made up, see `data/sample/README.md`),
split by merchant: 47 training merchants (705 rows) and 24 hold-out merchants (360 rows).
Every spelling of a hold-out merchant is in the hold-out part only.

**How the keywords were chosen.** Only from the training merchants: the general words in their
names (for example `restoran`, `klinik`, `pasaraya`, `bengkel`, `tadika`), common abbreviations
seen there (`rest`, `rst`, `kln`, `psraya`), the English equivalents of those words, and three
common Malaysian brands named in the brief (`grab`, `petronas`, `tnb`). The hold-out merchant
names were not looked at, the hold-out score was run once after the list was fixed, and the
list was not changed afterwards. A test (`test_seed_rules_never_use_a_holdout_merchant_name`)
checks that no keyword is a hold-out merchant name.

**How measured.** `python scripts/evaluate_rules.py` (hold-out) and
`python scripts/evaluate_rules.py train`: seed keyword rules only, no user rules, no model,
fresh in-memory database. A row is correct when the predicted category equals the label;
"Other" from "nothing matched" counts as correct when the label is Other.

**Result, measured 2026-12-04: 99/360 = 27.5% accuracy on hold-out merchants. The target of
85% is missed.**

| Category | Precision | Recall | Rows |
|---|---|---|---|
| Education | n/a (never predicted) | 0.0% | 30 |
| Entertainment | n/a (never predicted) | 0.0% | 30 |
| Food | n/a (never predicted) | 0.0% | 60 |
| Groceries | 100.0% | 64.4% | 45 |
| Health | n/a (never predicted) | 0.0% | 30 |
| Housing | 100.0% | 90.0% | 30 |
| Other | 10.8% | 100.0% | 30 |
| Shopping | 0.0% | 0.0% | 30 |
| Transport | 100.0% | 28.9% | 45 |
| Utilities | n/a (never predicted) | 0.0% | 30 |

For comparison, on the training merchants the same rules score 669/705 = 94.9% (Shopping
recall 73.3%, because `Mutiara Hijau Sdn Bhd` has no general word on purpose; the other misses
are dropped-letter spellings such as `KLINIK KSIHATAN`).

**What this means.**
- When a keyword fires it is almost always right (precision 100% in four categories), but on
  merchants it has never seen it rarely fires: 279 of 360 hold-out rows matched no keyword and fell through to Other.
  That is why Other has 100% recall and 10.8% precision.
- The gap between 94.9% (seen merchants) and 27.5% (unseen) is the honest cost of keyword
  rules: they only know the words they were given. The hold-out merchants use other words for
  the same kinds of business.
- The keyword list was kept to training-merchant words on purpose, so the figure is not
  inflated by words picked after seeing the test set. A broader everyday vocabulary chosen
  without the test set would likely score higher; any such change must be re-measured and
  recorded here with its date.
- In the app this means more rows land in "Other / needs review" for a new user. Each
  correction becomes a user rule, so the same merchant is right from the next import. On the
  November sample statement 68 of 177 rows need review after the first import.
- The model (AC15, next section) is meant for exactly this gap and is compared against these
  figures there.
- The data is made up with tidy patterns; real statements will differ.

## Model (AC15)

Code: `src/expenses/model.py`; train with `python scripts/train.py`, measure with
`python scripts/evaluate_model.py`. The fitted model is committed as
`models/categoriser.joblib` (about 450 KB) so the app works without training.

**What it is.** A scikit-learn `Pipeline`: `TfidfVectorizer(analyzer="char_wb",
ngram_range=(2, 5), sublinear_tf=True)` then `LogisticRegression` (default C = 1.0,
`max_iter=2000`, `random_state=42`). Character n-grams inside word boundaries let
`RESTRN`, `REST` and `RESTORAN` share pieces, so spelling variants and abbreviations still
look alike. Input is the normalised merchant text (case-folded, spaces collapsed), the same
text the rules see. Confidence = the highest predicted class probability.

**Training data.** Only the 705 rows of the 47 training-split merchants in
`data/sample/categorisation_labelled.csv`. The plan said about 1,000 rows; the labelled set has
1,065, but 360 belong to the 24 hold-out merchants and are kept out of training.

**Threshold: 0.30, chosen on training data only.** `GroupKFold(n_splits=5)` grouped by
merchant gives every training row a prediction from a model that never saw that merchant (like
the real hold-out). From the candidates 0.05, 0.10, ..., 0.95 the threshold is the **lowest at
which the guesses kept are right at least 50% of the time**. Reason: a wrong category the user
never looks at is worse than a row in the review list, so the model must at least be right more
often than wrong when it answers; the lowest such value keeps as many rows out of review as
possible. Below the threshold the model returns None and the row becomes Other + needs review.

Cross-validated guesses on the training merchants (out-of-fold, 705 rows; overall accuracy of
the top guess 23.5%):

| Threshold | Rows kept | Share kept | Kept guesses right |
|---|---|---|---|
| 0.20 | 453 | 64.3% | 27.2% |
| 0.25 | 239 | 33.9% | 36.4% |
| **0.30** | **123** | **17.4%** | **51.2%** |
| 0.35 | 48 | 6.8% | 68.8% |
| 0.40 | 16 | 2.3% | 56.2% |
| 0.50 | 0 | 0% | n/a |

If no candidate reached 50% the threshold would be "never" and the model would never answer.
Training is deterministic (fixed `random_state`, unshuffled `GroupKFold`): two runs of
`scripts/train.py` wrote byte-identical files.

**Result on the 24 hold-out merchants (360 rows), measured 2026-12-04.** "Coverage" = share of
rows not sent to review; "auto accuracy" = accuracy of those rows only.

| | Accuracy | Coverage | Auto accuracy |
|---|---|---|---|
| (a) rules only (AC14) | 99/360 = 27.5% | 22.5% | 85.2% |
| (b) model only (top guess, no threshold, no rules) | 93/360 = 25.8% | 100% | 25.8% |
| **(c) rules -> model -> Other (shipped)** | **122/360 = 33.9%** | **28.9%** | **88.5%** |

Per category, (b) model only:

| Category | Precision | Recall | Rows |
|---|---|---|---|
| Education | 0.0% | 0.0% | 30 |
| Entertainment | 17.3% | 30.0% | 30 |
| Food | 32.7% | 80.0% | 60 |
| Groceries | 44.7% | 75.6% | 45 |
| Health | 0.0% | 0.0% | 30 |
| Housing | n/a (never predicted) | 0.0% | 30 |
| Other | 50.0% | 3.3% | 30 |
| Shopping | 0.0% | 0.0% | 30 |
| Transport | 0.0% | 0.0% | 45 |
| Utilities | 20.0% | 3.3% | 30 |

Per category, (c) shipped pipeline (for (a) see the AC14 table above):

| Category | Precision | Recall | Rows |
|---|---|---|---|
| Education | n/a (never predicted) | 0.0% | 30 |
| Entertainment | n/a (never predicted) | 0.0% | 30 |
| Food | 100.0% | 36.7% | 60 |
| Groceries | 100.0% | 66.7% | 45 |
| Health | n/a (never predicted) | 0.0% | 30 |
| Housing | 100.0% | 90.0% | 30 |
| Other | 11.7% | 100.0% | 30 |
| Shopping | 0.0% | 0.0% | 30 |
| Transport | 100.0% | 28.9% | 45 |
| Utilities | n/a (never predicted) | 0.0% | 30 |

Confusion matrices (rows = actual, columns = predicted; column names shortened to 5 letters).

(a) rules only:

| actual / predicted | Educa | Enter | Food | Groce | Healt | Housi | Other | Shopp | Trans | Utili |
|---|---|---|---|---|---|---|---|---|---|---|
| Education | 0 | 0 | 0 | 0 | 0 | 0 | 18 | 12 | 0 | 0 |
| Entertainment | 0 | 0 | 0 | 0 | 0 | 0 | 30 | 0 | 0 | 0 |
| Food | 0 | 0 | 0 | 0 | 0 | 0 | 60 | 0 | 0 | 0 |
| Groceries | 0 | 0 | 0 | 29 | 0 | 0 | 16 | 0 | 0 | 0 |
| Health | 0 | 0 | 0 | 0 | 0 | 0 | 30 | 0 | 0 | 0 |
| Housing | 0 | 0 | 0 | 0 | 0 | 27 | 3 | 0 | 0 | 0 |
| Other | 0 | 0 | 0 | 0 | 0 | 0 | 30 | 0 | 0 | 0 |
| Shopping | 0 | 0 | 0 | 0 | 0 | 0 | 30 | 0 | 0 | 0 |
| Transport | 0 | 0 | 0 | 0 | 0 | 0 | 32 | 0 | 13 | 0 |
| Utilities | 0 | 0 | 0 | 0 | 0 | 0 | 30 | 0 | 0 | 0 |

(b) model only:

| actual / predicted | Educa | Enter | Food | Groce | Healt | Housi | Other | Shopp | Trans | Utili |
|---|---|---|---|---|---|---|---|---|---|---|
| Education | 0 | 0 | 4 | 6 | 0 | 0 | 0 | 20 | 0 | 0 |
| Entertainment | 0 | 9 | 20 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| Food | 0 | 0 | 48 | 0 | 0 | 0 | 0 | 12 | 0 | 0 |
| Groceries | 0 | 0 | 0 | 34 | 11 | 0 | 0 | 0 | 0 | 0 |
| Health | 0 | 1 | 14 | 1 | 0 | 0 | 0 | 7 | 7 | 0 |
| Housing | 0 | 13 | 4 | 13 | 0 | 0 | 0 | 0 | 0 | 0 |
| Other | 0 | 5 | 17 | 5 | 0 | 0 | 1 | 0 | 2 | 0 |
| Shopping | 0 | 2 | 17 | 7 | 0 | 0 | 0 | 0 | 0 | 4 |
| Transport | 10 | 14 | 17 | 4 | 0 | 0 | 0 | 0 | 0 | 0 |
| Utilities | 0 | 8 | 6 | 6 | 0 | 0 | 0 | 0 | 9 | 1 |

(c) shipped pipeline:

| actual / predicted | Educa | Enter | Food | Groce | Healt | Housi | Other | Shopp | Trans | Utili |
|---|---|---|---|---|---|---|---|---|---|---|
| Education | 0 | 0 | 0 | 0 | 0 | 0 | 18 | 12 | 0 | 0 |
| Entertainment | 0 | 0 | 0 | 0 | 0 | 0 | 30 | 0 | 0 | 0 |
| Food | 0 | 0 | 22 | 0 | 0 | 0 | 38 | 0 | 0 | 0 |
| Groceries | 0 | 0 | 0 | 30 | 0 | 0 | 15 | 0 | 0 | 0 |
| Health | 0 | 0 | 0 | 0 | 0 | 0 | 30 | 0 | 0 | 0 |
| Housing | 0 | 0 | 0 | 0 | 0 | 27 | 3 | 0 | 0 | 0 |
| Other | 0 | 0 | 0 | 0 | 0 | 0 | 30 | 0 | 0 | 0 |
| Shopping | 0 | 0 | 0 | 0 | 0 | 0 | 30 | 0 | 0 | 0 |
| Transport | 0 | 0 | 0 | 0 | 0 | 0 | 32 | 0 | 13 | 0 |
| Utilities | 0 | 0 | 0 | 0 | 0 | 0 | 30 | 0 | 0 | 0 |

**What this means.**
- **The model on its own does not beat rules** (25.8% vs 27.5%). With 47 training merchants it
  mostly learns merchant names and prefixes, not what kind of business a new name is: it calls
  most unknown text Food or Groceries, the two biggest categories.
- **In the shipped order it helps a little, with no new mistakes.** The model only sees the 279
  hold-out rows no keyword matched, and answers for 23 of them (all above 0.30): 22 Food and
  1 Groceries, all 23 right. Accuracy rises from 27.5% to 33.9%, coverage from 22.5% to 28.9%,
  and the accuracy of auto-categorised rows from 85.2% to 88.5% (the 12 wrong auto rows are the
  rules' own Education-as-Shopping mistakes). Because (c) beats (a), **the model is on by
  default**: `import_csv` uses `importers.categorise_with_model` (rules, then the model).
  Without the model file it falls back to rules only. On the November sample statement
  (177 rows) 46 rows need review after the first import with the model, against 68 with rules
  only; 22 rows are categorised by the model.
- **Still far below the 85% target.** 237 of 360 hold-out rows still go to review. Corrections
  turning into user rules (AC17) remain the main way a user's categories become right.
- **The threshold is a rough cut.** On training CV the guesses at 0.30 and above were right
  51% of the time; on the hold-out the model's own guesses at 0.30 and above were right 51 of 57
  times (89.5%), and all 23 that reached the pipeline were right. With 47 and 24 merchants these
  estimates are noisy; a few merchants more or less can move them a lot.
- **Honest caveats.** The data is made up by one generator, so spellings follow the same
  templates (`POS PURCHASE`, `DUITNOW QR`, `REF` numbers, a dropped vowel) in training and
  hold-out; that flatters a character model, and real statements will be messier. While building
  this I looked at hold-out scores for a few settings (C = 1 or 10; n-grams 2-4, 2-5, 3-5): all
  gave 25-27% model-only. The shipped settings are scikit-learn's default C with the planned 2-5
  range, not the best hold-out score, but the hold-out has now been seen, so treat 33.9% as an
  optimistic estimate.
- **Retraining:** see `docs/maintenance.md`. Re-run `scripts/evaluate_model.py` after every
  retrain and update this section with the date.

## Duplicates (AC18, AC19)

Code: `src/expenses/duplicates.py`. Key: transaction date, amount in sen, and merchant after
trimming, collapsing spaces and case-folding (requirements assumption 9). On every import each
new row is compared with saved rows of the same date and amount and with earlier rows of the
same file; a match sets `is_duplicate_flag = 1`. Nothing is deleted. The same amount and
merchant on another day is not flagged. Two genuine identical purchases on the same day will be
flagged; the user keeps the row (`keep_duplicate` clears the flag) or removes it
(`remove_duplicate`, which only deletes flagged rows).

A whole file imported before is caught earlier: `find_previous_import(conn, file_hash)` returns
the earlier `import_log` row with the same SHA-256 so the screen can name it and ask before
importing again. If the user goes ahead, every row of the repeat is flagged as a duplicate.

## Speed (AC7)

Importing and categorising the November sample statement (177 rows,
`statement_bank_a_2026_11.csv`) into an in-memory database with the app's default
categoriser (rules, then the model; model loaded once before timing, as the app does) took
**0.14-0.15 s** (three runs, 2026-12-04; Windows 10 laptop, Python 3.12.14). Rules only:
0.06 s. Target under 60 s: met.
Test: `tests/test_categorise.py::test_sample_month_imported_and_categorised_in_under_60_seconds`
(times the default path and checks the model categorised some rows).

## Receipt reading (AC11)

Code: `src/expenses/ocr.py` (file checks, text) and `src/expenses/parser.py` (fields).

**Getting the text (AC8).** A PDF with at least 20 characters in its text layer is read
directly with pdfplumber. Images, and PDFs without a text layer (scans), go through Tesseract 5
with `--psm 4` (one column of text, which is how a receipt is laid out) after a light clean-up
with Pillow: turn upright from the photo's rotation tag, grayscale, enlarge to about 1,500 px
wide if smaller, sharpen, stretch the contrast (`autocontrast`, 1% cut-off). Tesseract does its
own black/white thresholding, so no fixed threshold is applied (not tried against an
alternative; the clear samples already score 100%). A scanned PDF page is rendered
at 300 dpi in memory.

**Finding the fields (AC9).**
- *Total:* the last two-decimal amount on a line with TOTAL, GRAND TOTAL or JUMLAH (or on the
  next line, when OCR splits it), skipping lines with SUBTOTAL, SUB TOTAL, JUMLAH KECIL, CASH,
  TUNAI, CHANGE or BAKI. If several lines qualify (total before and after tax or rounding),
  the largest is the amount paid. Whole numbers are never read as money, so `TOTAL ITEMS: 3`
  gives no total.
- *Date:* the first valid date in the text, read day first: `DD/MM/YYYY`, `DD-MM-YYYY`,
  `DD.MM.YYYY`, the same with a 2-digit year (taken as 20YY), `YYYY-MM-DD`, `DD-Mon-YYYY`,
  `DD Mon YYYY`. Each candidate goes through `validate.parse_date`, so an impossible date like
  31/02 is skipped. A second date (return-by, exit time) is ignored.
- *Merchant:* the first line with at least three letters that is mostly letters and is not a
  header such as TAX INVOICE, OFFICIAL RECEIPT, CASH BILL or WELCOME.
- Anything not found is `None` and the form field stays blank for the user.

**Sample set.** 19 made-up receipts drawn by `scripts/make_sample_receipts.py`
(`data/sample/receipts/`, ground truth in `labels.csv`): 10 PNG, 3 JPG, 2 PDFs with a text
layer, 1 scanned PDF, all "clear"; and 3 "blurred" (Gaussian blur radius 1.5, 2.0 and 2.5,
contrast cut to 45%). Cases: subtotal vs total, SST and rounding, JUMLAH, GRAND TOTAL, no total
(the right answer is blank), two dates, header above the merchant, five date layouts, a
thousands comma.

**Result** (`python scripts/evaluate_receipts.py`, 2026-12-04, Windows 10 laptop, Python
3.12.14, Tesseract 5.5.3; two runs gave the same accuracy):

| Group | Receipts | merchant | date | total | date + total |
|---|---|---|---|---|---|
| clear | 16 | 16/16 = 100% | 16/16 = 100% | 16/16 = 100% | 16/16 = 100% |
| blurred | 3 | 1/3 = 33% | 1/3 = 33% | 1/3 = 33% | 0/3 = 0% |
| all | 19 | 17/19 = 89% | 17/19 = 89% | 17/19 = 89% | 16/19 = 84% |

Time per receipt (text extraction and parsing): mean 0.35 s, max 0.64 s (the scanned PDF).
Target under 10 s (NFR1): met. Target of at least 80% date + total on clear receipts: met
(100%).

Misses, all on blurred receipts:

| File | Missed | Read as (merchant, date, total) |
|---|---|---|
| r17_restoran_blur.png (radius 1.5) | total | 'RESTORAN ANJUNG SELERA', 2026-11-24, None |
| r18_kedai_runcit_blur.png (radius 2.0) | merchant, date | ') Jahan Varun, Baru Alcs Setar', 2026-11-26, 17.40 |
| r19_farmasi_blur.jpg (radius 2.5) | merchant, date, total | '\| ASRAASE Aaa A an', None, None |

**What this means.** The clear figure flatters the method: the receipts are drawn by a
program with one clean font, straight lines and white paper, so OCR reads them almost
perfectly. Real photos (creases, thermal-paper fade, angle, shadows) will be closer to the
blurred rows. The blurred misses show the two kinds of failure: a blank field (r17 total, r19)
the user simply fills in, and a confident wrong value (r18: the address taken as the merchant,
25 read as 26 in the date). The second kind is why nothing is saved until the user has checked
and confirmed the form (AC10, FR4).

## Forecast

Code: `src/expenses/forecast.py`. Requirements AC22, AC23; assumptions 7 and 8.

**Input.** Transactions with `txn_date` and `amount_sen`. Spend per month = sum of the
negative amounts, shown positive; credits (salary, refunds) are left out. A month counts
as a *full month* if it has at least one transaction; the current calendar month is
partial and left out (`today` is a parameter so tests can fix it). A calendar month with
no transactions at all is not a full month and is skipped, not counted as zero.

**Rules.**

| Full months | Shown |
|---|---|
| 0, 1, 2 | "Not enough data: a forecast needs at least 3 full months." No number. |
| 3 to 11 | Baseline = mean of the last 3 full months. Range = lowest to highest of those 3 months. |
| 12 or more | Baseline and simple exponential smoothing (SES) are compared; SES is used only if its MAE is lower. |

**Why min-max of the last 3 months for the baseline range.** With three values a standard
deviation is very unstable, and "mean +/- k x std" needs a k that cannot be checked on
three points. The lowest and highest of the months being averaged is what the user
actually spent recently, needs no assumption about the shape of the spread and is easy
to explain. The decision this screen supports is "do I have room for a new commitment,
using the high end to be safe" (requirements section 5), and the recent highest month
is a plain, honest high end. It is not a probability interval and is not labelled as one.

**SES.** level(1) = first month; level(t) = alpha x month(t) + (1 - alpha) x level(t-1);
the forecast for next month is the last level. Written out in a few lines (no
statsmodels). alpha is picked from 0.1, 0.2, ..., 0.9 as the value with the lowest
one-step-ahead MAE on the training months only.

**Comparison (AC23).** The last 6 full months are held back. For each held-back month,
both methods forecast it from the months before it only (rolling one-step-ahead, alpha
re-chosen each time on those earlier months), and the absolute error is recorded. SES is
used only if its mean absolute error is strictly lower than the baseline's; a tie keeps
the baseline. When SES is used, alpha is chosen once more on all months and the range is
the SES forecast plus or minus its held-back MAE (the typical size of its recent misses);
the low end is not allowed below RM 0.

### Real output: `data/sample/transactions.csv`

Run 2026-12-04 with `today = 2026-12-04`. Six full months, so baseline only (SES needs 12).

| Month | Spend |
|---|---|
| 2026-06 | RM 10,301.79 |
| 2026-07 | RM 10,732.11 |
| 2026-08 | RM 10,528.28 |
| 2026-09 | RM 10,419.56 |
| 2026-10 | RM 10,932.86 |
| 2026-11 | RM 9,820.95 |

Forecast for December 2026: **RM 10,391.12** (mean of Sep-Nov), range **RM 9,820.95 to
RM 10,932.86**. Method: baseline.

### 24-month synthetic comparison

Made-up series of monthly spend, seed 42 (`numpy.random.default_rng(42)`), run through
`forecast_next_month`. MAE over the last 6 months, rolling one step ahead.

| Series | Baseline MAE | SES MAE | Used | alpha | Forecast (range) |
|---|---|---|---|---|---|
| Flat, mean RM 4,000, noise sd RM 400 | RM 289.72 | RM 233.81 | SES | 0.1 | RM 4,029.99 (RM 3,796.18 - RM 4,263.79) |
| Rising RM 100 a month, noise sd RM 200 | RM 208.14 | RM 147.23 | SES | 0.9 | RM 6,345.24 (RM 6,198.01 - RM 6,492.47) |
| Level shift +RM 1,000 at month 12, noise sd RM 200 | RM 174.61 | RM 159.24 | SES | 0.9 | RM 4,772.84 (RM 4,613.60 - RM 4,932.09) |
| Repeating 3-month cycle RM 1,000 / 1,400 / 1,200 (unit test) | RM 133.33 | RM 152.19 | baseline | - | RM 1,200.00 (RM 1,000.00 - RM 1,400.00) |

Reading: on flat noise SES picks a small alpha (a long average, steadier than 3 months);
on a trend or a step it picks a large alpha and keeps up where the 3-month average lags.
On a regular 3-month cycle the 3-month average is always the cycle mean and SES loses, so
the baseline stays. Six held-back months is a small test: the winner can change with a
different seed, which is why the rule is "use SES only if it beats the baseline on this
user's own data", checked every time, not "SES is better".

**Limits.** One number per month, no seasonality (24 months would be too few to estimate
it). Large one-offs (a yearly insurance payment) move the baseline for three months.

## Unusual spend

Code: `src/expenses/unusual.py`. Requirement AC24.

**Rule.** Each spending transaction is compared with the spending transactions of the
same category dated *before* it (rows on the same date keep file order). It is checked
only when there are at least 10 such earlier entries; otherwise it is never flagged.

    median = median of earlier amounts
    MAD    = median of |earlier amount - median|
    robust z = 0.6745 x (amount - median) / MAD      flagged when z > 3.5

- **Median and MAD, not mean and standard deviation**: one big purchase pulls a mean and
  a standard deviation up and can hide the next one; the median and MAD barely move.
- **0.6745** makes MAD comparable with a standard deviation for normal data, and **3.5**
  is the cut-off Iglewicz and Hoaglin recommend for this modified z-score. Only amounts
  *above* the median are flagged (a very small purchase is not a risk).
- **MAD = 0** happens when more than half of the earlier entries are the same amount
  (rent, a subscription). The z-score cannot be computed, so the amount is flagged only if
  it is at least 3 times the median. A rent of RM 1,500.01 after ten RM 1,500.00 is not
  flagged; RM 4,500 is.
- **Only earlier entries** are used, so a transaction cannot raise its own median, and
  the flag on an old row does not change when new rows arrive.
- **Reason in words**, for example `RM 45.00 is about 4.5× the usual RM 10.00 for Food`
  ("usual" = the median).

### Real output: `data/sample/transactions.csv`

Run 2026-12-04 (needs the `category` column; in the app it will use the stored category).
1,015 spending rows checked; **1 flagged**:

| Date | Merchant | Amount | Reason |
|---|---|---|---|
| 2026-11-14 | Air Bersih Negeri Bhd | RM 209.23 | RM 209.23 is about 1.6× the usual RM 129.00 for Utilities |

Earlier Utilities rows: 21, median RM 129.00, MAD RM 14.79, robust z = 3.66.

**Honest reading: this is a false positive.** The water bill was RM 216.82 in June and
RM 200.34 in August, so RM 209.23 is normal for water. Utilities mixes four bills with
different usual amounts (broadband RM 129.00 every month, phone RM 68.00, electricity
about RM 115-180, water about RM 130-217). The fixed broadband bill sets the median and
keeps the MAD small, so the higher water bill looks unusual for the *category*. AC24 asks
for a per-category rule, and that is what is built; a per-merchant comparison (with a
category fallback for new merchants) would remove this case and is a possible next step.
No transaction in Food (587 rows), Transport or the other categories was flagged; the
sample generator has no planted outliers, so this run does not measure how many real
outliers are caught; the unit tests do that with a planted one.

### In the app: stored categories, and "Other" skipped (issues #3, #4)

The app checks unusual spend against the **stored** category, not the generator's label.
Before the model was added, the rules-only categoriser left 365 of the 1,027 demo rows in
Other, and Other mixes everything the rules did not recognise. A first run of the demo
flagged **56 rows, all in Other** (for example a RM 129.00 broadband bill "4.3× the usual
RM 29.94 for Other"): noise, not unusual spending. So `unusual.SKIPPED_CATEGORIES = {"Other"}`:
rows in Other are never flagged (test: `test_other_category_is_never_flagged`).

**Current demo (model on, 2026-12-04):** 254 of 1,027 rows are Other (242 need review),
111 rows are categorised by the model, and **0 rows are flagged unusual**. The water bill
above is not flagged in the app, because the app's Utilities history differs from the
labelled one (the RM 129.00 broadband bill is not in Utilities there), so the median is
different. This is luck of categorisation, not a fix: the per-category false positive can
still happen with real data (`docs/limitations.md`).
