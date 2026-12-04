"""Unusual spend flag (AC24).

A spending transaction is unusual when it is far above the earlier spending in its
category. "Far above" uses the median and the median absolute deviation (MAD), which a
few big one-offs cannot drag around the way they drag a mean and standard deviation:

    robust z = 0.6745 * (amount - median) / MAD,   flagged when z > 3.5

(Iglewicz and Hoaglin's modified z-score and their suggested cut-off.) Only categories
with at least 10 earlier entries are checked. When MAD is 0 (more than half the earlier
entries are the same amount, e.g. rent) z cannot be computed; then an amount is flagged
only if it is at least 3 times the median.
"""

import pandas as pd

MIN_PAST_ENTRIES = 10
Z_THRESHOLD = 3.5
MAD_ZERO_RATIO = 3.0
# "Other" is the catch-all for rows no rule recognised: rent-sized and coffee-sized
# payments mixed together, so it has no "usual" amount to compare with.
SKIPPED_CATEGORIES = {"Other"}


def rm(sen: float) -> str:
    return f"RM {sen / 100:,.2f}"


def unusual_reason(spend_sen: int, past_spend_sen: list[int], category: str) -> str | None:
    """Reason in words if `spend_sen` is unusual for this category, else None.

    Amounts are positive spend in sen.
    """
    if len(past_spend_sen) < MIN_PAST_ENTRIES:
        return None
    past = pd.Series(past_spend_sen, dtype="float64")
    median = past.median()
    mad = (past - median).abs().median()
    if spend_sen <= median or median <= 0:
        return None
    if mad == 0:
        flagged = spend_sen >= MAD_ZERO_RATIO * median
    else:
        flagged = 0.6745 * (spend_sen - median) / mad > Z_THRESHOLD
    if not flagged:
        return None
    return (
        f"{rm(spend_sen)} is about {spend_sen / median:.1f}× the usual "
        f"{rm(median)} for {category}"
    )


def flag_unusual(transactions: pd.DataFrame) -> pd.DataFrame:
    """Copy of `transactions` with `unusual` (bool) and `unusual_reason` columns.

    Needs `txn_date`, `amount_sen` and `category`. Each spending row is compared with the
    spending rows of the same category dated before it (earlier rows only, so a big
    purchase cannot hide itself by raising its own median). Credits and rows in
    SKIPPED_CATEGORIES are never flagged.
    """
    out = transactions.copy()
    out["unusual"] = False
    out["unusual_reason"] = None
    past_by_category: dict[str, list[int]] = {}
    # Stable sort, so rows on the same date keep file order.
    for idx in out.sort_values("txn_date", kind="stable").index:
        amount, category = out.at[idx, "amount_sen"], out.at[idx, "category"]
        if amount >= 0 or pd.isna(category) or category in SKIPPED_CATEGORIES:
            continue
        past = past_by_category.setdefault(category, [])
        reason = unusual_reason(-int(amount), past, category)
        if reason:
            out.at[idx, "unusual"] = True
            out.at[idx, "unusual_reason"] = reason
        past.append(-int(amount))
    return out
