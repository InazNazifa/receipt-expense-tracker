# User acceptance testing (UAT)

Status: **not yet run with a real tester.** This page holds the structure only. Results,
tester and sign-off are filled in by hand after a real person (not the author, not an AI)
has tried the app. Nothing below is a result until a tester's name or role and a date are
written next to it.

Scenarios come from `docs/requirements.md` section 8. Success measure (requirements
section 4): a real user finishes **4 of 4** scenarios without help.

## Scenarios and results

Tester: record a role or first name only, and only with the tester's permission.

| # | Scenario | Steps | Expected | Actual | Pass/Fail | Tester | Date |
|---|---|---|---|---|---|---|---|
| 1 | Import a statement and fix two categories (AC2, AC3, AC16, AC17) | Upload page: sample file `statement_bank_a_2026_11.csv`, check columns, Import. Transactions page: change the category of two rows marked "needs review". | Rows saved and rejected counts shown; columns guessed correctly; both category changes kept after moving to another page and back; the flag "needs review" gone on those rows. | | | | |
| 2 | Upload a receipt and confirm it (AC8, AC9, AC10) | Upload page, lower half: sample receipt, Read receipt, check and correct the form, Confirm and save. Repeat with another receipt and press Cancel. | Merchant, date and total pre-filled (blank if not found); after Confirm one new row appears on Transactions; after Cancel nothing is added. | | | | |
| 3 | Set a budget and exceed it (AC20, AC21) | Budgets page: month Nov 2026, pick a category, enter a limit lower than its spend (for example Food RM 500), Save budget. Also try `0`. | Bar with "Spent RM x of RM y, RM z left (n% used)"; red message "Over budget by RM x.xx"; `0` refused with a message. | | | | |
| 4 | Export and open the file in a spreadsheet (AC25, AC26) | Transactions page: set a date range, Export these rows as CSV, open the file in Excel or Google Sheets. | Same number of rows as the table; every field present; amounts readable; no cell runs as a formula. | | | | |

## Real-UAT script (for the tester, about 15 minutes)

Thank you for helping. You do not need any technical knowledge. You are testing the app, not
yourself: if something is confusing, that is a useful result. Please say out loud what you
are thinking, and do not ask for help unless you are stuck for more than a minute.

**Before you start**

- Open <https://receipt-expense-tracker-demo.streamlit.app> on a computer (Chrome, Edge or
  Firefox). If it says the app is asleep, click the button and wait about a minute.
- **Use only the sample files offered inside the app.** Do not upload your own statements
  or receipts: this is a public test server.
- The app already contains six months of made-up spending. Pages are in the left sidebar.

**Task 1: bring in a statement and fix categories (about 5 minutes)**

1. Go to **Upload**. Choose **Use a sample file** and pick `statement_bank_a_2026_11.csv`.
2. Look at the preview and the column choices. Do they look right? Click **Import**.
3. Read the message. How many rows were saved? Were any rejected?
4. Go to **Transactions**. Find two rows that say **needs review**.
5. Change each one's category to what you think is right.
6. Go to another page and come back. Are your two changes still there?

**Task 2: add a receipt (about 3 minutes)**

1. Go back to **Upload** and scroll to **Upload a receipt**.
2. Choose **Use a sample receipt**, pick any one, click **Read receipt**.
3. Check the merchant, date and total. Correct anything that looks wrong, then click
   **Confirm and save**.
4. Read a second receipt, but this time click **Cancel**. Was anything added?

**Task 3: set a budget (about 3 minutes)**

1. Go to **Budgets**. Pick the month **2026-11**.
2. Choose **Food**, type `500` as the monthly limit, click **Save budget**.
3. What does the page tell you about Food? Is it clear whether you are over budget, and by
   how much?
4. Try saving a limit of `0`. What happens?

**Task 4: export (about 3 minutes)**

1. Go to **Transactions**. In the sidebar, set the date range to November 2026 only.
2. Click **Export these rows as CSV** and open the file in Excel or Google Sheets.
3. Does the number of rows look the same as on screen? Can you read the amounts?

**Afterwards (1 minute)**

- Which task was hardest, and why?
- Was any word or message unclear?
- Would you use this for your own spending? What would stop you?

The person running the session writes what happened in the table above (Actual, Pass/Fail),
the tester's role or first name (with permission) and the date.

## Feedback and follow-up

| # | Feedback from the tester | Action | Issue / commit |
|---|---|---|---|
| | | | |

## Sign-off

To be completed by the real tester or stakeholder. An AI persona never signs off.

| Name or role | Date | Decision (accept / accept with changes / reject) | Comments |
|---|---|---|---|
| | | | |

## Pre-UAT dry run (AI)

The main session will paste the AI dry-run report here. It was produced by an AI persona
walking through the scenarios before the real session, to catch obvious problems. **It is
NOT a UAT result and NOT a sign-off.**
