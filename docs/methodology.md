# Methodology

Sections: categorisation (issue #2), forecast and unusual spend (issue #5). The model (AC15)
and receipt accuracy (issue #7) add sections later.

## Categorisation (AC12, AC13)

Code: `src/expenses/categorise.py`. Every transaction gets one of the 10 fixed categories, a
confidence from 0 to 1 and a `category_source`. The first step that matches wins:

| Step | Matches when | Category | Confidence | Source | Needs review |
|---|---|---|---|---|---|
| 1. User rule | a pattern saved from the user's own correction appears in the merchant | the user's | 1.0 | `user` | no |
| 2. Keyword rule | a built-in keyword appears in the merchant | the keyword's | 0.9 | `rule` | no |
| 3. Model | issue #5; the `model` argument is the slot, empty for now | the model's | graded | `model` | no |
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
- Issue #5's model (TF-IDF character n-grams) is meant for exactly this gap and will be
  compared against these figures (AC15).
- The data is made up with tidy patterns; real statements will differ.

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
`statement_bank_a_2026_11.csv`) into an in-memory database took **0.06 s** (three runs:
0.060-0.062 s; Windows 10 laptop, Python 3.12.14). Target under 60 s: met.
Test: `tests/test_categorise.py::test_sample_month_imported_and_categorised_in_under_60_seconds`.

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
With the rules-only categoriser, 365 of the 1,027 demo rows are Other, and Other mixes
everything the rules did not recognise. A first run of the demo flagged **56 rows, all in
Other** (for example a RM 129.00 broadband bill "4.3× the usual RM 29.94 for Other"): noise,
not unusual spending. So `unusual.SKIPPED_CATEGORIES = {"Other"}`: rows in Other are never
flagged (test: `test_other_category_is_never_flagged`). After the change the demo flags
**0 rows**. The water bill above is in Utilities in the app too, but is not flagged there:
the rules put the RM 129.00 broadband bill in Other, so the app's Utilities history has a
different median from the labelled one. Better categories (the model, issue #5) will bring more rows into real categories
and back under the check.
