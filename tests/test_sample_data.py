"""The committed sample files must be exactly what the generator makes, and must be big
enough for the requirements that use them."""

import csv
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample"


def load_generator():
    spec = importlib.util.spec_from_file_location("make_sample_data",
                                                  ROOT / "scripts" / "make_sample_data.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_rows(name: str) -> list[dict]:
    with (SAMPLE / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_generator_reproduces_committed_files(tmp_path):
    load_generator().main(tmp_path)
    for path in tmp_path.glob("*.csv"):
        assert path.read_bytes() == (SAMPLE / path.name).read_bytes(), path.name


def test_one_month_statement_has_at_least_150_rows():
    assert len(read_rows("statement_bank_a_2026_11.csv")) >= 150  # AC7


def test_history_covers_six_full_months():
    months = {r["txn_date"][:7] for r in read_rows("transactions.csv")}
    assert months == {f"2026-{m:02d}" for m in range(6, 12)}


def test_labelled_set_is_split_by_merchant():
    rows = read_rows("categorisation_labelled.csv")
    assert len(rows) >= 1000
    splits = {}
    for r in rows:
        splits.setdefault(r["merchant"], set()).add(r["split"])
    assert all(len(s) == 1 for s in splits.values())  # no merchant in both parts
    holdout_categories = {r["category"] for r in rows if r["split"] == "holdout"}
    assert len(holdout_categories) == 10  # every category is tested
