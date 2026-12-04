import pandas as pd

from expenses.unusual import flag_unusual, unusual_reason

USUAL_FOOD = [900, 1000, 1100, 950, 1050, 1000, 980, 1020, 1000, 1000]  # median RM 10.00


def test_fewer_than_10_past_entries_never_flagged():
    assert unusual_reason(1_000_000, USUAL_FOOD[:9], "Food") is None


def test_clear_outlier_flagged_with_reason_in_words():
    reason = unusual_reason(4500, USUAL_FOOD, "Food")
    assert reason == "RM 45.00 is about 4.5× the usual RM 10.00 for Food"


def test_normal_amounts_not_flagged():
    assert unusual_reason(1100, USUAL_FOOD, "Food") is None
    assert unusual_reason(100, USUAL_FOOD, "Food") is None  # far below is not "unusual spend"


def test_mad_zero_does_not_crash_and_uses_ratio_rule():
    rent = [150000] * 10  # MAD = 0
    assert unusual_reason(150000, rent, "Housing") is None
    assert unusual_reason(150001, rent, "Housing") is None
    assert unusual_reason(449999, rent, "Housing") is None
    assert "3.0× the usual RM 1,500.00 for Housing" in unusual_reason(450000, rent, "Housing")


def test_flag_unusual_uses_earlier_rows_of_the_same_category_only():
    rows = [{"txn_date": f"2026-06-{d:02d}", "amount_sen": -a, "category": "Food"}
            for d, a in enumerate(USUAL_FOOD, start=1)]
    rows += [
        {"txn_date": "2026-06-20", "amount_sen": -4500, "category": "Food"},  # 11th: flagged
        {"txn_date": "2026-06-20", "amount_sen": -4500, "category": "Health"},  # 1st Health
        {"txn_date": "2026-06-21", "amount_sen": 900000, "category": "Food"},  # credit
    ]
    out = flag_unusual(pd.DataFrame(rows))
    assert out["unusual"].tolist() == [False] * 10 + [True, False, False]
    assert out.loc[10, "unusual_reason"].startswith("RM 45.00 is about 4.5×")


def test_outlier_before_10_entries_is_not_flagged():
    rows = [{"txn_date": "2026-06-01", "amount_sen": -50000, "category": "Food"}]
    rows += [{"txn_date": f"2026-06-{d:02d}", "amount_sen": -1000, "category": "Food"}
             for d in range(2, 12)]
    assert not flag_unusual(pd.DataFrame(rows))["unusual"].any()


def test_other_category_is_never_flagged():
    rows = [{"txn_date": f"2026-06-{d:02d}", "amount_sen": -a, "category": "Other"}
            for d, a in enumerate(USUAL_FOOD, start=1)]
    rows.append({"txn_date": "2026-06-20", "amount_sen": -450000, "category": "Other"})
    assert not flag_unusual(pd.DataFrame(rows))["unusual"].any()
