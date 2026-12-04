-- Receipt & Expense Tracker: full data model (plan section 7).
-- All tables are created up front so later features do not need migrations.
-- Money is always INTEGER sen (RM 1.00 = 100). Spending is negative, income positive.
-- Safe to run more than once: IF NOT EXISTS / INSERT OR IGNORE.

CREATE TABLE IF NOT EXISTS categories (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS transactions (
    id                INTEGER PRIMARY KEY,
    txn_date          TEXT    NOT NULL,                 -- ISO date YYYY-MM-DD
    merchant          TEXT    NOT NULL,
    description       TEXT    NOT NULL,
    amount_sen        INTEGER NOT NULL,                 -- negative = spending
    category_id       INTEGER REFERENCES categories(id),  -- set by categorisation (issue #2)
    confidence        REAL CHECK (confidence BETWEEN 0 AND 1),
    category_source   TEXT CHECK (category_source IN ('rule', 'model', 'user')),
    needs_review      INTEGER NOT NULL DEFAULT 0 CHECK (needs_review IN (0, 1)),
    source            TEXT    NOT NULL CHECK (source IN ('csv', 'receipt', 'manual')),
    file_hash         TEXT,                             -- SHA-256 of the imported file
    is_duplicate_flag INTEGER NOT NULL DEFAULT 0 CHECK (is_duplicate_flag IN (0, 1)),
    created_at        TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions (txn_date);
CREATE INDEX IF NOT EXISTS idx_transactions_dup ON transactions (txn_date, amount_sen, merchant);

CREATE TABLE IF NOT EXISTS merchant_rules (
    id          INTEGER PRIMARY KEY,
    pattern     TEXT    NOT NULL,
    category_id INTEGER NOT NULL REFERENCES categories(id),
    created_by  TEXT    NOT NULL CHECK (created_by IN ('seed', 'user')),
    UNIQUE (pattern, created_by)
);

CREATE TABLE IF NOT EXISTS budgets (
    id          INTEGER PRIMARY KEY,
    category_id INTEGER NOT NULL REFERENCES categories(id),
    month       TEXT    NOT NULL,                       -- YYYY-MM
    limit_sen   INTEGER NOT NULL CHECK (limit_sen > 0),
    UNIQUE (category_id, month)
);

CREATE TABLE IF NOT EXISTS import_log (
    id             INTEGER PRIMARY KEY,
    file_name      TEXT    NOT NULL,
    file_hash      TEXT    NOT NULL,
    imported_at    TEXT    NOT NULL DEFAULT (datetime('now')),
    rows_ok        INTEGER NOT NULL,
    rows_rejected  INTEGER NOT NULL,
    reason_summary TEXT    NOT NULL
);

-- The fixed category list (AC12). Ids are fixed so tests and rules can refer to them.
INSERT OR IGNORE INTO categories (id, name) VALUES
    (1, 'Food'),
    (2, 'Groceries'),
    (3, 'Transport'),
    (4, 'Utilities'),
    (5, 'Housing'),
    (6, 'Health'),
    (7, 'Shopping'),
    (8, 'Entertainment'),
    (9, 'Education'),
    (10, 'Other');
