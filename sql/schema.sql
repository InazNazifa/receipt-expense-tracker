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

-- Built-in keyword rules (AC13), the single source of the seed rule list.
-- A rule matches when its pattern appears in the merchant as whole words, ignoring case.
-- Words were chosen from the TRAINING merchants of data/sample/categorisation_labelled.csv
-- (plus their English equivalents and a few common Malaysian brands: grab, petronas, tnb),
-- never from hold-out merchant names, so AC14 measures merchants the rules have not seen.
INSERT OR IGNORE INTO merchant_rules (pattern, category_id, created_by) VALUES
    -- Food
    ('restoran', 1, 'seed'), ('restaurant', 1, 'seed'), ('rest', 1, 'seed'),
    ('rst', 1, 'seed'), ('cafe', 1, 'seed'), ('kafe', 1, 'seed'), ('kopi', 1, 'seed'),
    ('bistro', 1, 'seed'), ('bakeri', 1, 'seed'), ('bakery', 1, 'seed'),
    ('mamak', 1, 'seed'), ('makan', 1, 'seed'), ('roti', 1, 'seed'), ('nasi', 1, 'seed'),
    -- Groceries
    ('pasaraya', 2, 'seed'), ('psraya', 2, 'seed'), ('hypermart', 2, 'seed'),
    ('supermarket', 2, 'seed'), ('runcit', 2, 'seed'), ('sayur', 2, 'seed'),
    ('pasar', 2, 'seed'), ('grocer', 2, 'seed'), ('grocery', 2, 'seed'),
    ('organik', 2, 'seed'),
    -- Transport
    ('stesen minyak', 3, 'seed'), ('minyak', 3, 'seed'), ('petrol', 3, 'seed'),
    ('petronas', 3, 'seed'), ('grab', 3, 'seed'), ('teksi', 3, 'seed'), ('taxi', 3, 'seed'),
    ('bas', 3, 'seed'), ('bus', 3, 'seed'), ('ekspres', 3, 'seed'), ('parking', 3, 'seed'),
    ('transit', 3, 'seed'), ('bengkel', 3, 'seed'), ('kereta', 3, 'seed'),
    -- Utilities
    ('elektrik', 4, 'seed'), ('tnb', 4, 'seed'), ('tenaga', 4, 'seed'),
    ('air bersih', 4, 'seed'), ('pembetungan', 4, 'seed'), ('telco', 4, 'seed'),
    ('postpaid', 4, 'seed'), ('prepaid', 4, 'seed'), ('internet', 4, 'seed'),
    -- Housing
    ('cukai pintu', 5, 'seed'), ('cukai', 5, 'seed'), ('majlis', 5, 'seed'),
    ('insurans rumah', 5, 'seed'), ('rumah', 5, 'seed'), ('kondo', 5, 'seed'),
    ('condo', 5, 'seed'), ('pengurusan', 5, 'seed'),
    -- Health
    ('klinik', 6, 'seed'), ('kln', 6, 'seed'), ('clinic', 6, 'seed'), ('farmasi', 6, 'seed'),
    ('pharmacy', 6, 'seed'), ('hospital', 6, 'seed'), ('gigi', 6, 'seed'),
    ('dental', 6, 'seed'),
    -- Shopping
    ('butik', 7, 'seed'), ('boutique', 7, 'seed'), ('baju', 7, 'seed'), ('serba', 7, 'seed'),
    ('beli-belah', 7, 'seed'), ('online', 7, 'seed'),
    -- Entertainment
    ('boling', 8, 'seed'), ('bowling', 8, 'seed'), ('karaoke', 8, 'seed'),
    ('game', 8, 'seed'), ('taman tema', 8, 'seed'), ('tiket', 8, 'seed'),
    ('ticket', 8, 'seed'), ('konsert', 8, 'seed'), ('concert', 8, 'seed'),
    -- Education
    ('kolej', 9, 'seed'), ('college', 9, 'seed'), ('tuisyen', 9, 'seed'),
    ('tuition', 9, 'seed'), ('tadika', 9, 'seed'), ('kindergarten', 9, 'seed'),
    ('sekolah', 9, 'seed'), ('school', 9, 'seed'),
    -- Other (known non-spending-category items: bank charges, donations, transfers)
    ('caj', 10, 'seed'), ('derma', 10, 'seed'), ('masjid', 10, 'seed'),
    ('transfer', 10, 'seed');
