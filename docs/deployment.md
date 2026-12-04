# Deployment

## Run locally

Needs Python 3.12 (`.python-version`).

```
git clone <repo-url>
cd receipt-expense-tracker
python -m venv .venv
.venv\Scripts\activate          # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Then start it in **local mode**, so your data is saved in a file:

```
# Windows PowerShell
$env:DEMO_MODE = "0"; streamlit run app.py
# macOS/Linux
DEMO_MODE=0 streamlit run app.py
```

The data goes to `data/private/expenses.db` (git-ignored). To use another file, set
`EXPENSES_DB_PATH` instead (setting it also turns on local mode). With neither setting, the
app starts in **demo mode**: sample data in memory, nothing saved.

The app does not read `.env` by itself; `.env.example` lists the setting names. Set them in
the shell as above.

**Tesseract:** needed only to read receipt photos and scanned PDFs (statements and PDFs with a
text layer work without it). On Windows install Tesseract 5; the app finds it through
`TESSERACT_CMD`, then `PATH`, then `C:\Program Files\Tesseract-OCR\tesseract.exe`. On Linux
`apt install tesseract-ocr`. `packages.txt` lists it for the host. If it is missing, the
Upload page says so and you can still add the expense by hand.

Development: `pip install -r requirements-dev.txt`, then `python -m pytest -q` and
`ruff check .`.

## Demo mode or local mode (AC32)

| `DEMO_MODE` | `EXPENSES_DB_PATH` | Mode |
|---|---|---|
| `1` / `true` / `yes` / `on` | anything | demo |
| `0` / `false` / `no` / `off` | empty | local, `data/private/expenses.db` |
| `0` or empty | set | local, that file |
| empty | empty | demo (safe default) |

Demo mode: each browser session gets its own in-memory database loaded from
`data/sample/transactions.csv` (through the normal importer and categoriser) plus four
budgets for the latest sample month. Edits and uploads stay in that session; closing the tab
or a server restart brings back the sample.

## Streamlit Community Cloud

1. Push the repository to GitHub.
2. On share.streamlit.io, **Create app** from the repository: branch `main`, main file
   `app.py`, Python **3.12** (Advanced settings).
3. **Secrets: none required.** With nothing set the app runs in demo mode, which is what the
   public demo needs. Optionally add `DEMO_MODE = "1"` in Secrets to make it explicit
   (root-level secrets are also visible as environment variables).
4. `requirements.txt` installs the Python packages; `packages.txt` installs `tesseract-ocr`
   for the later receipt feature.
5. `.streamlit/config.toml` is read from the repo: 5 MB upload limit, usage statistics off.

Hosting notes: the demo sleeps after about 12 hours without visitors (a visitor clicks to
wake it, which takes a minute); the server is public, so the Upload page says "Use sample
files only"; data in the demo may vanish on restart by design.

Demo link: `DEMO_URL_TBD`

## Rollback

Releases are tagged (`v1.0.0`, ...). If a deploy breaks the demo, redeploy the previous tag:
check out the tag, push it to `main` with a revert commit (`git revert <bad commit>`), or
point the Streamlit app at a branch made from the tag. Streamlit Cloud redeploys on push.
There is no server-side data to migrate: the demo always starts from the sample, and local
users keep their own `.db` file.
