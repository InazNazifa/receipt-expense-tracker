"""The Power BI Project files (AC34): every field a report visual uses exists in the TMDL
model, and the M queries read the CSVs the export script writes."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "powerbi" / "ExpenseTracker.SemanticModel" / "definition"
REPORT = ROOT / "powerbi" / "ExpenseTracker.Report" / "definition"


def unquote(name: str) -> str:
    return name.strip().strip("'")


def model_fields() -> set[tuple[str, str]]:
    """(table, column or measure) pairs declared in the TMDL table files."""
    fields = set()
    for path in (MODEL / "tables").glob("*.tmdl"):
        text = path.read_text(encoding="utf-8")
        table = unquote(re.search(r"^table (.+)$", text, re.MULTILINE).group(1))
        for name in re.findall(r"^\t(?:column|measure) ('[^']+'|\w+)", text, re.MULTILINE):
            fields.add((table, unquote(name)))
    return fields


def visual_fields(node) -> list[tuple[str, str]]:
    """Every Column or Measure reference anywhere in a visual.json."""
    found = []
    if isinstance(node, dict):
        for kind in ("Column", "Measure"):
            ref = node.get(kind)
            if isinstance(ref, dict) and "Property" in ref:
                found.append((ref["Expression"]["SourceRef"]["Entity"], ref["Property"]))
        for value in node.values():
            found += visual_fields(value)
    elif isinstance(node, list):
        for value in node:
            found += visual_fields(value)
    return found


def test_report_has_the_three_pages():
    pages = json.loads((REPORT / "pages" / "pages.json").read_text(encoding="utf-8"))
    names = [
        json.loads((REPORT / "pages" / p / "page.json").read_text(encoding="utf-8"))["displayName"]
        for p in pages["pageOrder"]
    ]
    assert names == ["Overview", "Category detail", "Budget vs actual"]


def test_every_visual_field_exists_in_the_model():
    fields = model_fields()
    visuals = list(REPORT.glob("pages/*/visuals/*/visual.json"))
    assert visuals
    for path in visuals:
        for field in visual_fields(json.loads(path.read_text(encoding="utf-8"))):
            assert field in fields, f"{path.parent.name}: {field}"


def test_model_has_the_required_measures():
    measures = {name for table, name in model_fields() if table == "Transactions"}
    assert {"Total Spend", "Previous Month", "Month-on-Month %", "Budget", "Variance",
            "3-Month Average"} <= measures


def test_m_queries_read_the_exported_csvs():
    text = "".join(p.read_text(encoding="utf-8") for p in (MODEL / "tables").glob("*.tmdl"))
    read = set(re.findall(r'DataFolder & "(\w+\.csv)"', text))
    assert read == {"fact_transactions.csv", "dim_category.csv", "dim_merchant.csv",
                    "budgets.csv"}
