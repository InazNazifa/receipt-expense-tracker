# User guide

This guide walks through the app step by step. It runs in two ways:

- **Demo** (<https://receipt-expense-tracker-demo.streamlit.app>, or no settings locally):
  sample data is already loaded. Anything you change lasts only until you close the tab.
  **Use the sample files only**, never a real statement. If nobody has used the demo for
  12 hours it is asleep: click the button to wake it and wait about a minute.
- **Local** (your own computer): your data is kept in a file on your computer and stays
  there. See `docs/deployment.md` to set it up.

Pick a page in the left sidebar: Upload (statements and receipts), Transactions, Dashboard,
Budgets, About.

## 1. Import a bank statement (Upload page)

1. Choose **Use a sample file** and pick one, or choose **Upload my own CSV** and select a
   `.csv` file (5 MB at most). Only CSV statements are read; export one from your online
   banking.
2. Check the **Preview**. Long card or account numbers are already hidden except the last
   4 digits.
3. Check the **Columns**. The app guesses which column is the date, the description and the
   amount. If a guess is wrong, pick the right column. Your bank may have one amount column,
   or separate **Debit** (money out) and **Credit** (money in) columns; fill in either the
   amount or debit/credit.
4. Click **Import**.
5. Read the result: how many rows were saved and how many were rejected. Each rejected row
   is listed with its row number in the file and the reason, naming the bad value (for
   example "amount 'abc' is not a number"). Fix
   those rows in the file and import them again if you need them.
6. The **Import log** lists every import with its counts. In the demo, the first entry,
   "Demo sample history (loaded at start)", is the sample data loaded for you.

If you pick a file you have already imported, the app warns you and names the earlier
import. Tick **Import it again anyway** only if you really mean to; every row would then be
added a second time and flagged as a possible duplicate.

In the demo, the three sample statements are September to November from the same history
that is already loaded, so their rows are flagged as possible duplicates (the message says
so). That shows the
duplicate check working.

![Upload page: sample file chosen, preview and column mapping](screenshots/upload.jpg)

## 2. Look at and correct your transactions (Transactions page)

1. Use the **Filters** in the sidebar: a date range and, if you like, some categories. The
   filters also apply to the Dashboard and the export.
2. The **flags** column tells you in words what to check:
   - **possible duplicate**: same date, amount and merchant as another row;
   - **needs review**: neither the rules nor the model recognised the merchant, so it was
     put in Other. Expect many of these at first; each one you correct is remembered;
   - **unusual**: far above your usual spending in that category, with the reason.
3. To correct a category, click the category cell and choose the right one. The change is
   saved at once, and the app remembers it: the same merchant gets that category in later
   imports.
4. Under **Possible duplicates**, pick a flagged row and click **Keep (it is genuine)** or
   **Remove this row**. To remove every flagged row shown at once (for example after
   importing the same month twice), tick **I have checked them** and click **Remove all
   possible duplicates**. Only flagged rows are removed; the first copy of each stays.
5. Click **Export these rows as CSV** to download exactly the rows in the table, with every
   field. Amounts are given in RM and in sen. Text that a spreadsheet could run as a formula
   starts with `'` so it opens safely.

![Transactions page: filtered table with the flags column and an editable category](screenshots/transactions.jpg)

### Delete all my data

Open **Delete all my data**, type `DELETE` and click the button. Every transaction, budget,
import log entry and category correction is removed. This cannot be undone. If you change
your mind, just do not type the word.

## 3. See where your money goes (Dashboard page)

- **Total spend** for the filtered period. Money coming in (salary, refunds) is not spend.
- **Latest month vs the month before**, in RM and percent. A minus sign means you spent
  less.
- **Top category (excl. Other)**: the named category where most of the money went. "Other" is left out because you cannot act on it; categorise those rows on the Transactions page instead.
- **Monthly trend**, **By category** and **Top 5 merchants**: every bar shows its amount, and
  **Show as a table** lists the same figures.
- **Next month forecast**: with at least 3 full months of data, the average of the last 3
  months and a range (for the 3-month average: the lowest to highest of those 3 months; it is
  not a probability). Check a new monthly cost fits under the high end. With less data it says "Not enough data". It is a rough guide.
- **Unusual spending**: transactions far above the usual for their category, with the
  reason.

![Dashboard: total spend, change from last month, top category and monthly trend](screenshots/dashboard.jpg)

## 4. Set a budget (Budgets page)

1. Pick the **Month**.
2. Choose a **Category**, type the **Monthly limit (RM)** (for example `500` or `1,250.50`)
   and click **Save budget**. Saving again for the same category and month replaces the
   limit. Zero, negative or non-numbers are refused with a message.
3. Each budget shows a bar and, in words, how much you spent, how much is left and the
   percent used. When you spend more than the limit, a red box says **Over budget by
   RM x.xx**. At exactly the limit there is no warning.

The sidebar filters do not apply here: a budget always covers the whole month.

![Budgets page: progress bars with spent, left and percent, one over budget](screenshots/budgets.jpg)

## 5. About page

What the app does, how your data is kept private, what it cannot do yet, and how it was
built.

## 6. Add a receipt (Upload page, lower half)

1. Under **Upload a receipt**, choose **Use a sample receipt** and pick one, or choose
   **Upload my own receipt** and select a `.jpg`, `.png` or `.pdf` (5 MB at most). In the demo,
   use the samples only.
2. Click **Read receipt**. The app reads the text (directly from a PDF that has text, or by
   OCR from a photo or scanned PDF). It takes about a second.
3. Check the form: **Merchant**, **Date** and **Total (RM)** are filled in with what was read.
   A blank field means it could not be found; fill it in. Correct anything read wrongly:
   blurred photos are often misread. Open **Text read from the receipt** to see what the app
   saw.
4. Click **Confirm and save** to add the receipt as one spending row. The message says
   "Saved spending of RM x" (spending shows as a negative amount in the table) and the
   category it was given; you can change it on the Transactions page like any row. If the same
   date, amount and merchant are already saved, it is flagged as a possible duplicate.
5. Or click **Cancel**: nothing is saved.

The receipt file itself is never kept, on disk or in the database; only the four confirmed
values are saved. Handwritten receipts are not supported.

![Receipt confirm form pre-filled with merchant, date and total](screenshots/receipt-confirm.jpg)
