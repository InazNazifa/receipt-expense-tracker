"""Compare rules, model and the shipped pipeline on the hold-out merchants (AC15).

    python scripts/evaluate_model.py

(a) rules only: seed keyword rules, else Other + review (the AC14 figure)
(b) model only: the model's top guess for every row, no threshold, no rules
(c) shipped:    keyword rules, then the model above its threshold, else Other + review

Uses the committed models/categoriser.joblib (trained on training merchants only by
scripts/train.py). Prints Markdown ready for docs/methodology.md.
"""

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))      # the package, without installing it
sys.path.insert(0, str(ROOT / "scripts"))  # to reuse evaluate() from evaluate_rules.py

from evaluate_rules import evaluate, percent

from expenses import db, model
from expenses.categorise import choose_category, load_rules, normalise

LABELLED = ROOT / "data" / "sample" / "categorisation_labelled.csv"


def report(actual: list[str], predicted: list[str], reviewed: list[bool]) -> dict:
    """evaluate()'s metrics plus coverage (share not sent to review), accuracy of the rows
    that were auto-categorised, and a confusion matrix {actual: {predicted: count}}."""
    result = evaluate(actual, predicted)
    auto = [(a, p) for a, p, r in zip(actual, predicted, reviewed, strict=True) if not r]
    result["coverage"] = len(auto) / len(actual)
    result["auto_accuracy"] = sum(a == p for a, p in auto) / len(auto) if auto else None
    names = sorted(set(actual) | set(predicted))
    result["confusion"] = {a: {p: 0 for p in names} for a in names}
    for a, p in zip(actual, predicted, strict=True):
        result["confusion"][a][p] += 1
    return result


def predict_all(descriptions: list[str]) -> dict[str, tuple[list[str], list[bool]]]:
    """(predicted category, sent to review) per row for each of (a), (b), (c)."""
    conn = db.connect(":memory:")
    _, keyword_rules = load_rules(conn)
    ids = db.category_ids(conn)
    conn.close()
    names = {i: name for name, i in ids.items()}
    pipeline, threshold = model.load()
    shipped_model = model.as_model(pipeline, threshold, ids)

    rules = [choose_category(d, [], keyword_rules) for d in descriptions]
    shipped = [choose_category(d, [], keyword_rules, shipped_model) for d in descriptions]
    model_only = list(pipeline.predict([normalise(d) for d in descriptions]))
    return {
        "(a) rules only": ([names[r.category_id] for r in rules], [r.needs_review for r in rules]),
        "(b) model only": (model_only, [False] * len(descriptions)),
        "(c) rules -> model -> Other": ([names[r.category_id] for r in shipped],
                                        [r.needs_review for r in shipped]),
    }


def print_report(title: str, result: dict) -> None:
    auto = percent(result["auto_accuracy"])
    print(f"### {title}\n")
    print(f"Accuracy {result['correct']}/{result['rows']} = {percent(result['accuracy'])}; "
          f"coverage {percent(result['coverage'])}; accuracy of auto-categorised rows {auto}\n")
    print("| Category | Precision | Recall | Rows |")
    print("|---|---|---|---|")
    for category, m in result["per_category"].items():
        print(f"| {category} | {percent(m['precision'])} | {percent(m['recall'])} "
              f"| {m['support']} |")
    names = list(result["confusion"])
    print("\nConfusion matrix (rows = actual, columns = predicted):\n")
    print("| actual / predicted | " + " | ".join(n[:5] for n in names) + " |")
    print("|---" * (len(names) + 1) + "|")
    for a in names:
        print(f"| {a} | " + " | ".join(str(result["confusion"][a][p]) for p in names) + " |")
    print()


def main() -> dict[str, dict]:
    with LABELLED.open(encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["split"] == "holdout"]
    actual = [r["category"] for r in rows]
    _, threshold = model.load()
    print(f"Hold-out merchants: {len({r['merchant'] for r in rows})}, rows: {len(rows)}, "
          f"model threshold: {threshold}\n")
    results = {}
    for title, (predicted, reviewed) in predict_all([r["description"] for r in rows]).items():
        results[title] = report(actual, predicted, reviewed)
        print_report(title, results[title])
    return results


if __name__ == "__main__":
    main()
