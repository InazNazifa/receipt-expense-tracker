from datetime import date

import pandas as pd
import pytest

from expenses.forecast import (
    NOT_ENOUGH_DATA,
    forecast_from_transactions,
    forecast_next_month,
    monthly_spend,
    ses_forecast,
)

TODAY = date(2026, 12, 4)


def months_of_spend(spends_sen: list[int], first: str = "2024-12") -> pd.DataFrame:
    """One spending transaction per month, plus a salary credit each month."""
    start = pd.Period(first, "M")
    rows = []
    for i, spend in enumerate(spends_sen):
        day = str((start + i).start_time.date().replace(day=15))
        rows.append({"txn_date": day, "amount_sen": -spend})
        rows.append({"txn_date": day, "amount_sen": 850000})  # credit, must be ignored
    return pd.DataFrame(rows)


@pytest.mark.parametrize("n", [0, 1, 2])
def test_fewer_than_3_months_gives_no_number(n):
    txns = months_of_spend([100000] * n, first="2026-09")[: 2 * n]
    result = forecast_from_transactions(txns, TODAY)
    assert result.message == NOT_ENOUGH_DATA
    assert result.method is None
    assert result.point_sen is None and result.low_sen is None and result.high_sen is None


def test_three_months_gives_baseline_and_min_max_range():
    txns = months_of_spend([100000, 130000, 160000], first="2026-09")  # Sep, Oct, Nov
    result = forecast_from_transactions(txns, TODAY)
    assert result.method == "baseline"
    assert result.point_sen == 130000
    assert (result.low_sen, result.high_sen) == (100000, 160000)
    assert result.mae_ses_sen is None  # SES not tried below 12 months


def test_credits_are_excluded():
    totals = monthly_spend(months_of_spend([100000, 200000, 300000], first="2026-09"), TODAY)
    assert totals.to_dict() == {"2026-09": 100000, "2026-10": 200000, "2026-11": 300000}


def test_current_partial_month_is_excluded():
    txns = months_of_spend([100000, 100000, 999999], first="2026-10")  # Oct, Nov, Dec
    totals = monthly_spend(txns, TODAY)
    assert list(totals.index) == ["2026-10", "2026-11"]
    assert forecast_from_transactions(txns, TODAY).message == NOT_ENOUGH_DATA


def test_month_without_transactions_is_not_a_full_month():
    txns = pd.DataFrame(
        {"txn_date": ["2026-07-01", "2026-09-01", "2026-11-01"], "amount_sen": [-100, -200, -300]}
    )
    assert list(monthly_spend(txns, TODAY).index) == ["2026-07", "2026-09", "2026-11"]


def test_last_three_months_only_are_averaged():
    result = forecast_next_month([900000, 100000, 200000, 300000])
    assert result.point_sen == 200000
    assert (result.low_sen, result.high_sen) == (100000, 300000)


def test_ses_is_used_when_it_beats_the_baseline_24_months():
    # A steady rise: the 3-month average lags two months behind, SES with a high alpha keeps up.
    spends = [100000 + 10000 * i for i in range(24)]
    result = forecast_from_transactions(months_of_spend(spends), TODAY)
    assert result.months_used == 24
    assert result.mae_ses_sen < result.mae_baseline_sen
    assert result.method == "ses"
    assert result.alpha == 0.9
    assert result.low_sen < result.point_sen < result.high_sen
    assert abs((result.high_sen - result.point_sen) - result.mae_ses_sen) <= 1  # rounding


def test_baseline_is_kept_when_ses_does_not_beat_it_24_months():
    # A repeating 3-month pattern: the 3-month average is always the cycle mean (120,000),
    # while SES chases the last month and is wrong more often.
    spends = [100000, 140000, 120000] * 8
    result = forecast_from_transactions(months_of_spend(spends), TODAY)
    assert result.mae_baseline_sen < result.mae_ses_sen
    assert result.method == "baseline"
    assert result.point_sen == 120000
    assert "did not beat" in result.message


def test_ses_not_tried_with_11_months():
    result = forecast_next_month([100000 + 10000 * i for i in range(11)])
    assert result.method == "baseline"
    assert result.mae_ses_sen is None


def test_ses_forecast_by_hand():
    # level: 100 -> 0.5*200 + 0.5*100 = 150 -> 0.5*100 + 0.5*150 = 125
    assert ses_forecast([100, 200, 100], 0.5) == 125
