"""Measure receipt reading on the made-up samples (AC11, NFR1).

    python scripts/evaluate_receipts.py

Runs ocr.extract_text and parser.parse_receipt on every file in data/sample/receipts/,
compares with labels.csv and prints per-field accuracy for clear and blurred receipts,
the time per receipt and every miss, as Markdown for docs/methodology.md.
Needs Tesseract installed (see README).
"""

import csv
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))  # so the script runs without installing the package

from expenses.ocr import extract_text
from expenses.parser import parse_receipt

RECEIPTS = ROOT / "data" / "sample" / "receipts"
FIELDS = ["merchant", "date", "total", "date + total"]


def score(label: dict, draft) -> dict[str, bool]:
    """Which fields the parser got right. A missing total is right only if found as None."""
    expected_total = int(label["total_sen"]) if label["total_sen"] else None
    date_ok = draft.txn_date == label["date"]
    total_ok = draft.total_sen == expected_total
    merchant_ok = (draft.merchant or "").casefold() == label["merchant"].casefold()
    return {"merchant": merchant_ok, "date": date_ok, "total": total_ok,
            "date + total": date_ok and total_ok}


def main() -> None:
    with open(RECEIPTS / "labels.csv", encoding="utf-8") as f:
        labels = list(csv.DictReader(f))
    results = []  # (label, scores, seconds, draft)
    for label in labels:
        data = (RECEIPTS / label["file"]).read_bytes()
        start = time.perf_counter()
        draft = parse_receipt(extract_text(label["file"], data))
        seconds = time.perf_counter() - start
        results.append((label, score(label, draft), seconds, draft))

    print("| Group | Receipts | " + " | ".join(FIELDS) + " |")
    print("|---|---|" + "---|" * len(FIELDS))
    for group in ("clear", "blurred", "all"):
        rows = [r for r in results if group == "all" or r[0]["quality"] == group]
        cells = []
        for field in FIELDS:
            right = sum(r[1][field] for r in rows)
            cells.append(f"{right}/{len(rows)} = {right / len(rows):.0%}")
        print(f"| {group} | {len(rows)} | " + " | ".join(cells) + " |")

    times = [r[2] for r in results]
    print(f"\nTime per receipt: mean {sum(times) / len(times):.2f} s, "
          f"max {max(times):.2f} s ({len(times)} receipts, target under 10 s).")

    print("\n| File | Quality | Missed | Read as |")
    print("|---|---|---|---|")
    for label, scores, _, draft in results:
        missed = [f for f in ("merchant", "date", "total") if not scores[f]]
        if missed:
            read_as = f"{draft.merchant!r}, {draft.txn_date}, {draft.total_sen}"
            print(f"| {label['file']} | {label['quality']} | {', '.join(missed)} | {read_as} |")


if __name__ == "__main__":
    main()
