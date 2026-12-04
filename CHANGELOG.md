# Changelog

## [Unreleased]
- Repository scaffold, CI.
- CSV statement import (issue #1): file and row checks, header guessing (amount or debit/credit), amounts as integer sen, day-first dates, card-number masking, import log. Full SQLite schema with the 10 categories. Seeded sample data generator and made-up sample files. Docs: data dictionary, design, controls, testing.
- Forecast and unusual spend (issue #5, AC22-AC24): 3-month baseline with min-max range, exponential smoothing with 12+ months used only if it beats the baseline on held-back months, median/MAD unusual-spend flag with the reason in words. Docs: methodology (Forecast, Unusual spend).
