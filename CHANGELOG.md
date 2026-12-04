# Changelog

## [Unreleased]
- Repository scaffold, CI.
- CSV statement import (issue #1): file and row checks, header guessing (amount or debit/credit), amounts as integer sen, day-first dates, card-number masking, import log. Full SQLite schema with the 10 categories. Seeded sample data generator and made-up sample files. Docs: data dictionary, design, controls, testing.
<<<<<<< HEAD
- Forecast and unusual spend (issue #5, AC22-AC24): 3-month baseline with min-max range, exponential smoothing with 12+ months used only if it beats the baseline on held-back months, median/MAD unusual-spend flag with the reason in words. Docs: methodology (Forecast, Unusual spend).
=======
- Categorisation, corrections and duplicates (issue #2): user merchant rules, then 90 built-in keyword rules (seeded in `sql/schema.sql`), else Other with a review flag; a model slot for issue #5. `correct_category` saves a user rule used by later imports. Duplicate flagging on import, keep/remove of flagged rows, re-import detection by file hash. `scripts/evaluate_rules.py`: rules-only accuracy on hold-out merchants 27.5% (target 85% missed, published in `docs/methodology.md`). AC7 timing 0.06 s for 177 rows.
>>>>>>> origin/main
