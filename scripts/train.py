"""Retrain the categorisation model (AC15) and save it to models/categoriser.joblib.

    python scripts/train.py

Uses only the training-split merchants of data/sample/categorisation_labelled.csv; the
hold-out merchants are left for scripts/evaluate_model.py. Deterministic (fixed
random_state, unshuffled GroupKFold): the same data gives the same model and threshold.
"""

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))  # so the script runs without installing the package

from expenses import model
from expenses.categorise import normalise

LABELLED = ROOT / "data" / "sample" / "categorisation_labelled.csv"


def training_rows() -> list[dict]:
    with LABELLED.open(encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["split"] == "train"]


def main() -> float:
    rows = training_rows()
    texts = [normalise(r["description"]) for r in rows]  # what the model sees in the app
    pipeline, threshold = model.train(texts, [r["category"] for r in rows],
                                      [r["merchant"] for r in rows])
    model.save(pipeline, threshold)
    print(f"Trained on {len(rows)} rows, {len({r['merchant'] for r in rows})} merchants.")
    print(f"Threshold (grouped 5-fold CV, lowest with >= {model.MIN_AUTO_ACCURACY:.0%} right): "
          f"{threshold}")
    print(f"Saved {model.MODEL_PATH.relative_to(ROOT)}")
    return threshold


if __name__ == "__main__":
    main()
