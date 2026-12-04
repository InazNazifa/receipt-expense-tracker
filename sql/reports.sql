-- Report queries. Each query starts with a "-- name: <name>" line and is loaded by
-- expenses.db.read_query(name). Values are passed as named parameters (:month), never
-- pasted into the SQL text.

-- name: monthly_spend
-- Total spending per calendar month, shown as a positive number of sen.
-- Credits (salary, refunds) are excluded from spend (requirements assumption 7).
SELECT substr(txn_date, 1, 7) AS month,
       -SUM(amount_sen)       AS spend_sen,
       COUNT(*)               AS txn_count
FROM transactions
WHERE amount_sen < 0
GROUP BY month
ORDER BY month;

-- name: spend_by_category
-- Spending per category for one month (:month = 'YYYY-MM').
-- Uncategorised rows (before issue #2 runs) are reported as 'Other'.
SELECT COALESCE(c.name, 'Other') AS category,
       -SUM(t.amount_sen)        AS spend_sen
FROM transactions AS t
LEFT JOIN categories AS c ON c.id = t.category_id
WHERE t.amount_sen < 0
  AND substr(t.txn_date, 1, 7) = :month
GROUP BY category
ORDER BY spend_sen DESC;
