# Deployment

## Run locally

Needs Python 3.12 (`.python-version`) and git.

```
git clone https://github.com/InazNazifa/receipt-expense-tracker.git
cd receipt-expense-tracker
py -3.12 -m venv .venv          # Windows; on macOS/Linux: python3.12 -m venv .venv
.venv\Scripts\activate          # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt # or requirements-dev.txt to also get pytest and ruff
```

`streamlit run app.py` with no settings starts in demo mode (sample data in memory) at
http://localhost:8501.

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
`sudo apt install tesseract-ocr`; on macOS `brew install tesseract`. Installation guide:
<https://tesseract-ocr.github.io/tessdoc/Installation.html>. `packages.txt` lists it for the host. If it is missing, the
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

1. Push the repository to GitHub: `InazNazifa/receipt-expense-tracker` (public).
2. On share.streamlit.io, **Create app** from the repository: branch `main`, main file
   `app.py`, Python **3.12** (Advanced settings), custom subdomain
   `receipt-expense-tracker-demo`.
3. **Secrets: none required.** With nothing set the app runs in demo mode, which is what the
   public demo needs. Optionally add `DEMO_MODE = "1"` in Secrets to make it explicit
   (root-level secrets are also visible as environment variables).
4. `requirements.txt` installs the Python packages; `packages.txt` installs `tesseract-ocr`
   so receipt photos can be read on the host.
5. `.streamlit/config.toml` is read from the repo: 5 MB upload limit, usage statistics off.

Hosting notes: the demo sleeps after about 12 hours without visitors (a visitor clicks to
wake it, which takes a minute); the server is public, so the Upload page says "Use sample
files only"; data in the demo may vanish on restart by design.

Demo link: <https://receipt-expense-tracker-demo.streamlit.app>

## Secrets

**None are required.** The app makes no outside calls and needs no keys or passwords.

| Where | How | Used for |
|---|---|---|
| Local | shell environment variables; names listed in `.env.example` (`DEMO_MODE`, `EXPENSES_DB_PATH`, `TESSERACT_CMD`). The app does not read a `.env` file itself; `.env` is git-ignored in case you keep values there. | demo/local mode, database path, Tesseract path |
| Streamlit Community Cloud | app Settings > Secrets (TOML); root-level values are also exposed as environment variables | optional `DEMO_MODE = "1"` |
| GitHub Actions | not needed; CI uses no secrets | |

If a real secret is ever added, keep it only in `.env` / Streamlit Secrets, add its name to
`.env.example`, and check the git history before every push.

## Rollback

Releases are tagged (`v1.0.0`, ...). Streamlit Cloud redeploys `main` on every push, so a
rollback is a change to `main` (or to the branch the app follows):

1. **Revert the bad commit** (preferred, keeps history): `git revert <bad commit>`, open a
   pull request, merge; the demo redeploys.
2. **Go back to a release** when several commits are bad: on a new branch from `main`, run
   `git checkout vX.Y.Z -- .` (files as they were at that tag; delete by hand any file
   added after it), commit "Roll back to
   vX.Y.Z", open a pull request and merge. History is kept; nothing is force-pushed.
3. Check the demo in a private browser window: it loads, the sample data appears, and the
   Upload page shows "Use sample files only".

There is no server-side data to migrate: the demo always starts from the sample, and local
users keep their own `.db` file (back it up before upgrading; see `docs/maintenance.md`).
