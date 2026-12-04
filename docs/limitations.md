# Limitations

What the tool cannot do, the known issues in v1.0.0, and ideas for later. Figures come from
`docs/methodology.md` and `docs/testing.md`; all were measured on made-up data.

## What it cannot do

- **No bank connection.** You export a CSV from online banking and upload it. Excel, OFX/QIF
  and PDF statements are not read.
- **MYR only.** No other currency and no conversion. Dates are read day-first
  (`03/04/2026` is 3 April).
- **Receipts:** printed receipts only (photo or PDF, up to 5 pages). No handwriting, no line
  items (only merchant, date and total), no tax breakdown.
- **Single user.** No accounts, no login, no sharing. Anyone who can open the local app can
  see and change its data.
- **No automatic decisions.** It never deletes duplicates, never moves money and never
  saves a receipt without your confirmation. Forecasts and flags are prompts to look, not
  advice.
- **Out of scope by design** (requirements section 6): mobile app, tax advice, recurring-bill
  detection, hosted storage of real data.

## Known issues

| Issue | Why | What to do now |
|---|---|---|
| **Categorisation far below target on new merchants: 27.5% rules only, 33.9% with the model, target 85% (AC14, AC15)** | Keyword rules only know the words they were given, and the hold-out merchants were made up with other words for the same kinds of business (no shared vocabulary). The model was trained on 47 made-up merchants, so it learns names and prefixes rather than what kind of business a new name is. When it does answer it is usually right (88.5% of auto-categorised rows), but 237 of 360 test rows still go to review. The 33.9% is also optimistic, because the hold-out was looked at while choosing settings. | Correct rows marked "needs review"; each correction becomes a rule for that merchant. Next ideas below. |
| **Unusual spend can flag a normal bill (false positive)** | AC24 compares each amount with its *category*. Utilities mixes a fixed RM 129 broadband bill with water bills of RM 130-217, so a normal water bill of RM 209.23 looked unusual in the labelled sample. The app does not flag it (its categories differ), but the same can happen with real data. | Read the reason given; ignore the flag if the amount is normal for that merchant. |
| **Unusual spend never checks "Other"** | Other mixes everything unrecognised, so it has no usual amount; checking it flagged 56 rows of noise. | Categorise Other rows so they come under the check. |
| **Blurred receipts fail: 0/3 date + total correct** (16/16 on clear ones) | The samples are drawn by a program with a clean font; blur and low contrast defeat OCR. Real photos (creases, faded thermal paper, angle) will be read less well than the clear samples. One blurred receipt gave a confident wrong merchant and date, not a blank. | Always check the form before confirming; fill in or correct what was read. |
| **Power BI budgets differ from the demo budgets** | Power BI uses made-up limits for every category and month (`powerbi/data/budgets.csv`); the app demo sets four limits for Nov 2026 (`demo.DEMO_BUDGETS_SEN`). Only spend totals are meant to match. | Compare spend, not budgets, between the two. |
| **Power BI data folder is a fixed path** | The `DataFolder` parameter holds the author's folder. | Change it once (Transform data > Edit parameters), see `powerbi/README.md`. |
| **Refunds are not netted against spend or budgets** | Spend counts debits only (requirements assumption 7); credits such as refunds are stored but left out. A refunded purchase still counts as spent. | Mentally subtract large refunds, or correct the budget. |
| **Demo data resets** | The hosted demo keeps changes in your browser session only; a new session or a server restart brings back the sample. It sleeps after 12 hours without visitors. | Run locally (`DEMO_MODE=0`) to keep data. |
| **No real bank formats tested** | Only the three made-up layouts in `data/sample/` were tested. Real exports may have extra header lines, footers, other column names or other date styles. | Map the columns by hand; rows that fail are listed with the reason. |
| **Forecast is simple** | Needs 3 full months; 3-month average with a min-max range; exponential smoothing only with 12+ months. No seasonality; a yearly bill moves the baseline for three months. | Treat it as a rough guide. |
| **Duplicate rule is strict and simple** | Same date, amount and merchant. Two genuine identical purchases on the same day are flagged; the same charge posted on two days is not. | Keep or remove each flagged row yourself. |
| **Some About page wording lags the model** | The About page says categories come from keyword rules (about 1 in 4 right on unseen merchants); since the model is on, the figure is about 1 in 3. | Wording fix in a later release. |

## Next ideas

1. **Better categories:** a broader everyday keyword list chosen without the test set; more
   and more varied training merchants (or real, consented, anonymised data); re-measure on a
   fresh hold-out that has never been looked at.
2. **Unusual spend per merchant**, falling back to the category for new merchants, to remove
   the mixed-bill false positive.
3. **Net refunds** against the original purchase's category and month.
4. **Receipts:** try thresholding and deskewing for real photos, and measure on a set of
   real (consented) receipt photos.
5. **Bank presets:** saved column mappings for common Malaysian bank exports, tested on real
   (anonymised) samples.
6. **Budgets:** roll-over and a warning when a category reaches 80%.
7. **Power BI:** a relative data folder or a parameter set on first open; publish to the
   Power BI service.
