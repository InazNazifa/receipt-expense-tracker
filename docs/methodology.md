# Methodology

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
