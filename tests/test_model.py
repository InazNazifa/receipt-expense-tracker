import importlib.util
from pathlib import Path

import numpy as np
import pytest

from expenses import db, model
from expenses.categorise import choose_category, load_rules
from expenses.importers import import_csv

ROOT = Path(__file__).resolve().parents[1]
FOOD, GROCERIES, SHOPPING, OTHER = 1, 2, 7, 10

# Tiny made-up training set: 6 merchants, 3 spellings each, 2 categories.
MERCHANTS = {
    "kopi sedap": "Food", "nasi lemak mak": "Food", "mee goreng ali": "Food",
    "buku pintar": "Education", "tuisyen cemerlang": "Education", "kelas muzik": "Education",
}
TINY = [(spelling, category, merchant)
        for merchant, category in MERCHANTS.items()
        for spelling in (merchant, f"pos purchase {merchant}", f"{merchant} kl ref123")]


@pytest.fixture
def conn():
    connection = db.connect(":memory:")
    yield connection
    connection.close()


@pytest.fixture(scope="module")
def tiny_model():
    texts, categories, merchants = zip(*TINY, strict=True)
    return model.train(list(texts), list(categories), list(merchants), n_splits=3)


def load_evaluate_model():
    spec = importlib.util.spec_from_file_location("evaluate_model",
                                                  ROOT / "scripts" / "evaluate_model.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_model_trains_on_a_tiny_dataset(tiny_model):
    pipeline, threshold = tiny_model
    assert threshold in model.THRESHOLDS or threshold == model.NEVER
    assert list(pipeline.predict(["kopi sedap", "buku pintar"])) == ["Food", "Education"]


def test_guess_below_threshold_is_none(tiny_model):
    pipeline, _ = tiny_model
    assert model.guess(pipeline, 0.99, "zzzz") is None  # two classes: nothing is 99% sure
    category, confidence = model.guess(pipeline, 0.0, "kopi sedap")
    assert category == "Food" and 0.5 < confidence <= 1.0


def test_as_model_returns_category_id_or_none(tiny_model):
    pipeline, _ = tiny_model
    ids = {"Food": FOOD, "Education": 9}
    assert model.as_model(pipeline, 0.0, ids)("kopi sedap")[0] == FOOD
    assert model.as_model(pipeline, 0.99, ids)("kopi sedap") is None


def test_threshold_is_lowest_with_enough_right_guesses():
    confidence = np.array([0.9, 0.8, 0.45, 0.4, 0.2, 0.1])
    correct = np.array([True, True, False, True, False, False])
    # lowest candidate 0.05 keeps all 6, 3 right = 50%: already enough
    assert model.choose_threshold(correct, confidence) == 0.05
    correct = np.array([True, False, False, False, False, False])
    # only the 0.9 guess is right; at 0.45 1/3 kept are right, at 0.50 1/2 = 50%
    assert model.choose_threshold(correct, confidence) == 0.5
    assert model.choose_threshold(np.zeros(6, dtype=bool), confidence) == model.NEVER


def test_save_and_load_round_trip(tiny_model, tmp_path):
    pipeline, _ = tiny_model
    path = tmp_path / "m.joblib"
    model.save(pipeline, 0.3, path)
    loaded, threshold = model.load(path)
    assert threshold == 0.3
    assert list(loaded.predict(["kopi sedap"])) == ["Food"]
    assert model.load_model(path)("kopi sedap")[0] == FOOD


def test_load_model_missing_file_gives_none(tmp_path):
    assert model.load_model(tmp_path / "missing.joblib") is None


def test_order_user_rule_then_keyword_then_model_then_other(conn):  # AC13 + AC15
    shipped = model.load_model()
    assert shipped is not None  # models/categoriser.joblib is committed
    _, keywords = load_rules(conn)
    user = [("restoran abc", GROCERIES)]
    assert choose_category("RESTORAN ABC", user, keywords, shipped).source == "user"
    assert choose_category("RESTORAN ABC", [], keywords, shipped).source == "rule"
    # a training merchant with no keyword on purpose: only the model knows it
    result = choose_category("POS PURCHASE MUTIARA HIJAU SDN BHD", [], keywords, shipped)
    assert (result.category_id, result.source, result.needs_review) == (SHOPPING, "model", False)
    assert result.confidence >= 0.3
    result = choose_category("ZQX HOLDINGS", [], keywords, shipped)  # model unsure
    assert (result.category_id, result.source, result.needs_review) == (OTHER, "rule", True)


def test_import_uses_the_model_by_default(conn):
    data = b"Date,Description,Amount\n01/11/2026,MUTIARA HIJAU SDN BHD,-10.00\n"
    import_csv(conn, "a.csv", data)
    row = db.fetch_transactions(conn)[0]
    assert (row["category_id"], row["category_source"]) == (SHOPPING, "model")


def test_report_on_a_small_fixture():
    result = load_evaluate_model().report(
        actual=["Food", "Food", "Health", "Other"],
        predicted=["Food", "Other", "Food", "Other"],
        reviewed=[False, True, False, True],
    )
    assert result["accuracy"] == 0.5
    assert result["coverage"] == 0.5
    assert result["auto_accuracy"] == 0.5  # Food right, Health-as-Food wrong
    assert result["confusion"]["Food"] == {"Food": 1, "Health": 0, "Other": 1}
    assert result["confusion"]["Health"]["Food"] == 1


def test_methodology_shows_the_measured_model_figures(capsys):  # AC15: real numbers published
    results = load_evaluate_model().main()
    capsys.readouterr()
    methodology = (ROOT / "docs" / "methodology.md").read_text(encoding="utf-8")
    for result in results.values():
        assert f"{result['correct']}/{result['rows']}" in methodology
