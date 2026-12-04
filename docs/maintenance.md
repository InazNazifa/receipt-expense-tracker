# Maintenance

## Retrain the categoriser

The categorisation model (AC15) is the committed file `models/categoriser.joblib`. Retrain it
when the labelled set `data/sample/categorisation_labelled.csv` changes (new merchants or
spellings), or after upgrading scikit-learn (a pickled model is only guaranteed to load with
the version that saved it; `requirements.txt` pins `scikit-learn==1.9.1`).

1. From the repo root: `python scripts/train.py`. It trains on the training-split merchants
   only, chooses the threshold by merchant-grouped 5-fold cross-validation, prints it and
   overwrites `models/categoriser.joblib`. Same data and versions give the same file.
2. `python scripts/evaluate_model.py` and copy the new figures, with the date, into the
   "Model (AC15)" section of `docs/methodology.md`.
3. If (c) rules -> model -> Other no longer beats (a) rules only, make rules the default:
   in `src/expenses/importers.py` set `import_csv`'s `categorise` default to
   `categorise_transaction`, and say so in `docs/methodology.md` (AC15).
4. `python -m pytest -q` (one test checks the published figures match the model) and
   `ruff check .`, then commit the model file and the docs together.

Never load a model file from anywhere else (see `docs/controls.md`).

## Routine tasks

Run every command from the repo root with the virtual environment active. After any change,
run `python -m pytest -q` and `ruff check .` before committing.

### Add or change a built-in merchant rule

Built-in keywords are the `INSERT INTO merchant_rules ... 'seed'` rows at the end of
`sql/schema.sql` (the only list).

1. Add a row `('keyword', <category id>, 'seed')`, lower case, whole words (ids 1 Food ...
   10 Other, see `docs/data-dictionary.md`). Do not use a hold-out merchant name from
   `data/sample/categorisation_labelled.csv`: a test fails if you do, because it would
   inflate the AC14 figure.
2. `python scripts/evaluate_rules.py` and `python scripts/evaluate_model.py`; copy the new
   figures, with the date, into `docs/methodology.md` (a test checks the model figures match).
3. Existing databases pick up new seed rows the next time the app opens them
   (`INSERT OR IGNORE`); rows already saved are not re-categorised.

A user's own corrections are rules too (`created_by = 'user'`), made from the Transactions
page; they need no maintenance.

### Retrain and re-evaluate the model

See "Retrain the categoriser" above: `scripts/train.py`, then `scripts/evaluate_model.py`,
then update `docs/methodology.md`.

### Regenerate the sample data

```
python scripts/make_sample_data.py        # statements, transactions.csv, labelled set (seed 42)
python scripts/make_sample_receipts.py    # 19 receipts and labels.csv
python scripts/export_powerbi.py          # Power BI CSVs from transactions.csv
```

The same seed gives byte-identical files (tested). If you change a generator on purpose,
re-run all three, then the evaluation scripts (`evaluate_rules.py`, `evaluate_model.py`,
`evaluate_receipts.py`) and update the figures in `docs/methodology.md`,
`docs/testing.md` and `powerbi/README.md`.

### Refresh the Power BI report

1. `python scripts/export_powerbi.py` (rewrites `powerbi/data/*.csv`).
2. Open `powerbi/ExpenseTracker.pbip` in Power BI Desktop; if this is a new computer, set
   Transform data > Edit parameters > `DataFolder` to your `powerbi\data\` folder (with the
   trailing backslash).
3. Home > Refresh. Check Total Spend against the expected values in `powerbi/README.md`.
4. Save, then File > Save as `ExpenseTracker.pbix`; retake the screenshots in
   `powerbi/screenshots/` if the visuals changed.

### Update dependencies

Versions are pinned in `requirements.txt` (app) and `requirements-dev.txt` (pytest, ruff).

1. In a fresh virtual environment: `pip install -U <package>` for the package to update, or
   check `pip list --outdated`.
2. Write the new version into the requirements file (`==`, exact pin).
3. `python -m pytest -q`, `ruff check .`, and open the app once (`streamlit run app.py`).
4. **scikit-learn:** a new version may not load the saved model. Retrain
   (`scripts/train.py`) and re-evaluate in the same commit.
5. Commit; CI installs the pinned versions on Ubuntu with Python 3.12.

### Back up and restore (local mode)

All data is one SQLite file, `data/private/expenses.db` by default (or `EXPENSES_DB_PATH`).
Backup = close the app and copy that file somewhere safe. Restore = copy it back. To start
fresh, use "Delete all my data" or delete the file (the app creates a new, empty one).

## Common faults

| Symptom | Cause | Fix |
|---|---|---|
| "Receipt reading is not available ..." on the Upload page | Tesseract is not installed or not found | Install Tesseract 5 (see `docs/deployment.md`); on Windows put it in `C:\Program Files\Tesseract-OCR` or set `TESSERACT_CMD` to `tesseract.exe`. PDFs with a text layer and manual entry still work. |
| Demo link shows "This app has gone to sleep" | No visitors for 12 hours (Streamlit Community Cloud) | Click the wake-up button and wait about a minute. |
| Demo shows an error after a push | Bad deploy | See Rollback in `docs/deployment.md`; check the app logs on share.streamlit.io. |
| `Port 8501 is already in use` | Another Streamlit app is running | Close it, or `streamlit run app.py --server.port 8502`. |
| Categories are worse than expected, no `model` in category_source | `models/categoriser.joblib` is missing or failed to load, so the app runs rules only (no error shown) | Restore the file from git (`git checkout -- models/categoriser.joblib`) or retrain with `scripts/train.py`. |
| Model fails to load after an upgrade | scikit-learn version differs from the one that saved it | Retrain, or go back to the pinned version. |
| `ModuleNotFoundError` (streamlit, pandas, ...) | Virtual environment not active, or requirements not installed | Activate `.venv` and `pip install -r requirements-dev.txt`. |
| Local data gone | App started in demo mode (no `DEMO_MODE=0` / `EXPENSES_DB_PATH`) | Start in local mode; the file in `data/private/` is still there. |
| Power BI shows "could not find file" | `DataFolder` points to another computer's folder | Edit the parameter (see above). |

## Handover notes

- **Where things are:** screens in `app.py` only; all logic in `src/expenses/`; all SQL in
  `sql/schema.sql` and `sql/reports.sql`; scripts for data, training and evaluation in
  `scripts/`; design and reasons in `docs/design.md`.
- **What to watch:** categorisation accuracy is the weak point (`docs/limitations.md`);
  any change to rules, model or data must be re-measured and the dated figures updated in
  `docs/methodology.md`. Tests check that published figures match the code.
- **Data rules:** only made-up or openly licensed data in `data/sample/`; no real statements,
  receipts or keys in the repo; `*.db` and `data/private/` are git-ignored.
- **Releases:** one issue per change, a branch and a pull request; CI must pass; tag releases
  `vX.Y.Z` and add a `CHANGELOG.md` entry. Streamlit Cloud redeploys `main` on every push.
- **Secrets:** none are needed. If one is ever added, put it in `.env` locally (listed by name
  in `.env.example`) and in Streamlit Secrets online, never in git.
- **UAT:** real user acceptance results and sign-off belong in `docs/uat.md`; re-run the four
  scenarios after a change to import, receipts, budgets or export.
