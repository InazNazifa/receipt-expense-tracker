import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load_script():
    spec = importlib.util.spec_from_file_location("evaluate_rules",
                                                  ROOT / "scripts" / "evaluate_rules.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_metrics_on_a_hand_worked_example():
    result = load_script().evaluate(
        actual=["Food", "Food", "Food", "Health"],
        predicted=["Food", "Other", "Food", "Food"],
    )
    assert result["accuracy"] == 0.5
    food = result["per_category"]["Food"]
    assert food["precision"] == pytest.approx(2 / 3)  # 3 called Food, 2 right
    assert food["recall"] == pytest.approx(2 / 3)     # 3 truly Food, 2 found
    assert result["per_category"]["Health"] == {"precision": None, "recall": 0.0, "support": 1}
    assert result["per_category"]["Other"]["recall"] is None


def test_methodology_shows_the_measured_holdout_figure(capsys):  # AC14: real number published
    result = load_script().main("holdout")
    capsys.readouterr()
    methodology = (ROOT / "docs" / "methodology.md").read_text(encoding="utf-8")
    assert f"{result['correct']}/{result['rows']}" in methodology
    assert result["rows"] == 360
