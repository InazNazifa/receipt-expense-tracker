# Maintenance

## Retrain the categoriser

The categorisation model (AC15) is the committed file `models/categoriser.joblib`. Retrain it
when the labelled set `data/sample/categorisation_labelled.csv` changes (new merchants or
spellings), or after upgrading scikit-learn (a pickled model is only guaranteed to load with
the version that saved it; `requirements.txt` pins `scikit-learn==1.9.1`).

1. From the repo root: `python scripts/train.py`. It trains on the training-split merchants
   only, chooses the threshold by merchant-grouped 5-fold cross-validation, prints it and
   overwrites `models/categoriser.joblib`. Same data and versions give the same file.
2. `python scripts/evaluate_model.py` and copy the new figures, with the date, into the
   "Model (AC15)" section of `docs/methodology.md`.
3. If (c) rules -> model -> Other no longer beats (a) rules only, make rules the default:
   in `src/expenses/importers.py` set `import_csv`'s `categorise` default to
   `categorise_transaction`, and say so in `docs/methodology.md` (AC15).
4. `python -m pytest -q` (one test checks the published figures match the model) and
   `ruff check .`, then commit the model file and the docs together.

Never load a model file from anywhere else (see `docs/controls.md`).
