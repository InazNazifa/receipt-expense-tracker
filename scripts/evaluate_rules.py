"""Measure rules-only categorisation on the labelled set (AC14).

    python scripts/evaluate_rules.py            # hold-out merchants (the AC14 figure)
    python scripts/evaluate_rules.py train      # training merchants, for comparison

Uses only the built-in keyword rules (no user rules, no model) from sql/schema.sql, on a
fresh in-memory database. Prints accuracy and per-category precision and recall as Markdown,
ready for docs/methodology.md.
"""

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))  # so the script runs without installing the package

from expenses import db
from expenses.categorise import choose_category, load_rules

LABELLED = ROOT / "data" / "sample" / "categorisation_labelled.csv"


def predict(descriptions: list[str]) -> list[str]:
    """Category name for each description, using the seed keyword rules only."""
    conn = db.connect(":memory:")
    _, keyword_rules = load_rules(conn)
    names = {i: name for name, i in db.category_ids(conn).items()}
    conn.close()
    return [names[choose_category(d, [], keyword_rules).category_id] for d in descriptions]


def evaluate(actual: list[str], predicted: list[str]) -> dict:
    """Accuracy, and precision/recall per category. Precision = of the rows given this
    category, how many were right; recall = of the rows truly in it, how many were found.
    A category never predicted has precision None (nothing to divide by)."""
    pairs = list(zip(actual, predicted, strict=True))
    per_category = {}
    for category in sorted(set(actual) | set(predicted)):
        true_pos = sum(1 for a, p in pairs if a == category and p == category)
        predicted_n = sum(1 for _, p in pairs if p == category)
        actual_n = sum(1 for a, _ in pairs if a == category)
        per_category[category] = {
            "precision": true_pos / predicted_n if predicted_n else None,
            "recall": true_pos / actual_n if actual_n else None,
            "support": actual_n,
        }
    correct = sum(1 for a, p in pairs if a == p)
    return {"rows": len(pairs), "correct": correct, "accuracy": correct / len(pairs),
            "per_category": per_category}


def percent(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def main(split: str = "holdout") -> dict:
    with LABELLED.open(encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["split"] == split]
    result = evaluate([r["category"] for r in rows], predict([r["description"] for r in rows]))
    print(f"Split: {split}, rows: {result['rows']}, merchants: "
          f"{len({r['merchant'] for r in rows})}")
    print(f"Accuracy: {result['correct']}/{result['rows']} = {percent(result['accuracy'])}\n")
    print("| Category | Precision | Recall | Rows |")
    print("|---|---|---|---|")
    for category, m in result["per_category"].items():
        print(f"| {category} | {percent(m['precision'])} | {percent(m['recall'])} "
              f"| {m['support']} |")
    return result


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "holdout")
