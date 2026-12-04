# Methodology

Status: issue #2 (rules-only categorisation, duplicates). The model (AC15), forecast and
unusual spend (issue #5) and receipt accuracy (issue #7) add sections later.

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
