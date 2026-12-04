"""Next-month spend forecast (AC22, AC23).

All money is integer sen. Spend is shown as a positive number; credits are left out
(requirements assumption 7). A "full month" is a calendar month with at least one
transaction, and the current (partial) month is left out (assumption 8).

Method, chosen by how much history there is:
- fewer than 3 full months: "not enough data", no number;
- 3 or more: baseline = mean of the last 3 months, range = lowest to highest of those 3;
- 12 or more: also simple exponential smoothing (SES). Both are scored on the last
  HOLDOUT_MONTHS months, one step ahead, by mean absolute error (MAE). SES is used only
  if its MAE is lower; then the range is the SES forecast plus or minus its MAE.
"""

from dataclasses import dataclass
from datetime import date

import pandas as pd

MIN_MONTHS = 3
SES_MIN_MONTHS = 12
HOLDOUT_MONTHS = 6
ALPHAS = [round(a / 10, 1) for a in range(1, 10)]  # 0.1 to 0.9
NOT_ENOUGH_DATA = "Not enough data: a forecast needs at least 3 full months."


@dataclass
class Forecast:
    message: str
    method: str | None = None  # "baseline", "ses" or None when there is not enough data
    point_sen: int | None = None
    low_sen: int | None = None
    high_sen: int | None = None
    months_used: int = 0
    mae_baseline_sen: int | None = None  # only filled when SES was tried (12+ months)
    mae_ses_sen: int | None = None
    alpha: float | None = None


def monthly_spend(transactions: pd.DataFrame, today: date) -> pd.Series:
    """Spend per full month in sen (positive), indexed by 'YYYY-MM', oldest first.

    `transactions` needs `txn_date` (ISO text or date) and `amount_sen` columns.
    """
    if transactions.empty:
        return pd.Series(dtype="int64")
    months = pd.to_datetime(transactions["txn_date"]).dt.strftime("%Y-%m")
    spend = (-transactions["amount_sen"]).where(transactions["amount_sen"] < 0, 0)
    # Group every transaction so a month with only credits still counts as a month (spend 0).
    totals = spend.groupby(months).sum().sort_index()
    return totals[totals.index < today.strftime("%Y-%m")].astype("int64")


def baseline(history: list[int]) -> float:
    return sum(history[-3:]) / 3


def ses_forecast(history: list[int], alpha: float) -> float:
    """Simple exponential smoothing: the last smoothed level is the next-month forecast."""
    level = history[0]
    for value in history[1:]:
        level = alpha * value + (1 - alpha) * level
    return level


def choose_alpha(history: list[int]) -> float:
    """Alpha with the lowest one-step-ahead MAE inside `history` (training data only)."""
    def train_mae(alpha: float) -> float:
        errors = [abs(history[t] - ses_forecast(history[:t], alpha)) for t in range(1, len(history))]
        return sum(errors) / len(errors)

    return min(ALPHAS, key=train_mae)


def compare_on_holdout(history: list[int]) -> tuple[float, float]:
    """Rolling one-step-ahead MAE of (baseline, SES) over the last HOLDOUT_MONTHS months.

    For each held-back month only the months before it are used, alpha included.
    """
    baseline_errors, ses_errors = [], []
    for t in range(len(history) - HOLDOUT_MONTHS, len(history)):
        train = history[:t]
        baseline_errors.append(abs(history[t] - baseline(train)))
        ses_errors.append(abs(history[t] - ses_forecast(train, choose_alpha(train))))
    return sum(baseline_errors) / HOLDOUT_MONTHS, sum(ses_errors) / HOLDOUT_MONTHS


def forecast_next_month(monthly: pd.Series | list[int]) -> Forecast:
    """Forecast next month's spend from full-month totals in sen, oldest first."""
    history = [int(v) for v in monthly]
    n = len(history)
    if n < MIN_MONTHS:
        return Forecast(message=NOT_ENOUGH_DATA, months_used=n)

    last3 = history[-3:]
    result = Forecast(
        message="Baseline: average of the last 3 full months.",
        method="baseline",
        point_sen=round(baseline(history)),
        low_sen=min(last3),
        high_sen=max(last3),
        months_used=n,
    )
    if n < SES_MIN_MONTHS:
        return result

    mae_base, mae_ses = compare_on_holdout(history)
    result.mae_baseline_sen, result.mae_ses_sen = round(mae_base), round(mae_ses)
    if mae_ses < mae_base:
        alpha = choose_alpha(history)
        point = ses_forecast(history, alpha)
        result.message = (
            f"Exponential smoothing: beat the 3-month average on the last {HOLDOUT_MONTHS} months."
        )
        result.method, result.alpha = "ses", alpha
        result.point_sen = round(point)
        result.low_sen = max(0, round(point - mae_ses))
        result.high_sen = round(point + mae_ses)
    else:
        result.message = (
            f"Baseline: exponential smoothing did not beat the 3-month average "
            f"on the last {HOLDOUT_MONTHS} months."
        )
    return result


def forecast_from_transactions(transactions: pd.DataFrame, today: date) -> Forecast:
    return forecast_next_month(monthly_spend(transactions, today))
