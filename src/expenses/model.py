"""Categorisation model (AC15): TF-IDF on character n-grams + logistic regression.

It sits in the `model` slot of categorise.choose_category, after the user's rules and the
keyword rules. It sees the normalised merchant text and returns (category_id, confidence),
or None when its confidence is below the threshold, so the row falls through to
"Other" + needs review.

Train with `python scripts/train.py`; that writes models/categoriser.joblib, which is
committed so the app works without training. Only that file is ever loaded (see
docs/controls.md): unpickling runs code, so never point load_model at an uploaded file.
"""

from functools import cache
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import Pipeline

from expenses import db
from expenses.categorise import Model

MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / "categoriser.joblib"
RANDOM_STATE = 42
# Candidate thresholds 0.05, 0.10, ..., 0.95. The chosen one is the lowest whose
# cross-validated guesses are right at least MIN_AUTO_ACCURACY of the time.
THRESHOLDS = [round(0.05 * i, 2) for i in range(1, 20)]
MIN_AUTO_ACCURACY = 0.5
NEVER = float("inf")  # threshold when no candidate is good enough: the model never answers


def build_pipeline() -> Pipeline:
    """char_wb n-grams of 2-5 letters inside word boundaries, so 'restrn' still shares
    'res', 'rest' with 'restoran'. sublinear_tf stops a repeated word dominating."""
    return Pipeline([
        ("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)),
        ("logreg", LogisticRegression(max_iter=2000, random_state=RANDOM_STATE)),
    ])


def out_of_fold_guesses(
    texts: list[str], categories: list[str], groups: list[str], n_splits: int = 5
) -> tuple[np.ndarray, np.ndarray]:
    """(guessed category, confidence) for each row, each from a model that never saw the
    row's merchant: folds are grouped by merchant, like the real hold-out split."""
    pipeline = build_pipeline()
    proba = cross_val_predict(pipeline, texts, categories, groups=groups,
                              cv=GroupKFold(n_splits=n_splits), method="predict_proba")
    classes = np.array(sorted(set(categories)))  # same order sklearn uses for the columns
    return classes[proba.argmax(axis=1)], proba.max(axis=1)


def choose_threshold(correct: np.ndarray, confidence: np.ndarray) -> float:
    """Lowest candidate threshold at which the guesses kept (confidence >= threshold) are
    right at least MIN_AUTO_ACCURACY of the time. A wrong category the user never sees is
    worse than a row in the review list, so the model must be right more often than wrong."""
    for threshold in THRESHOLDS:
        kept = confidence >= threshold
        if kept.any() and correct[kept].mean() >= MIN_AUTO_ACCURACY:
            return threshold
    return NEVER


def train(
    texts: list[str], categories: list[str], groups: list[str], n_splits: int = 5
) -> tuple[Pipeline, float]:
    """Choose the threshold by grouped cross-validation, then fit on all the given rows."""
    guessed, confidence = out_of_fold_guesses(texts, categories, groups, n_splits)
    threshold = choose_threshold(guessed == np.array(categories), confidence)
    return build_pipeline().fit(texts, categories), threshold


def guess(pipeline: Pipeline, threshold: float, text: str) -> tuple[str, float] | None:
    """(category name, confidence) or None when below the threshold."""
    proba = pipeline.predict_proba([text])[0]
    best = int(proba.argmax())
    if proba[best] < threshold:
        return None
    return str(pipeline.classes_[best]), float(proba[best])


def as_model(pipeline: Pipeline, threshold: float, category_ids: dict[str, int]) -> Model:
    """Wrap the pipeline as the callable categorise.choose_category expects."""
    def model(text: str) -> tuple[int, float] | None:
        result = guess(pipeline, threshold, text)
        return None if result is None else (category_ids[result[0]], result[1])
    return model


def save(pipeline: Pipeline, threshold: float, path: Path = MODEL_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"pipeline": pipeline, "threshold": threshold}, path)


def load(path: Path = MODEL_PATH) -> tuple[Pipeline, float]:
    """The repo's own model file only; joblib (pickle) runs code when loading."""
    saved = joblib.load(path)
    return saved["pipeline"], saved["threshold"]


@cache
def load_model(path: Path = MODEL_PATH) -> Model | None:
    """The shipped model as a `Model` callable, loaded once; None if the file is missing,
    in which case categorisation is rules only."""
    if not path.exists():
        return None
    pipeline, threshold = load(path)
    conn = db.connect(":memory:")  # category name -> id from the fixed list in the schema
    category_ids = db.category_ids(conn)
    conn.close()
    return as_model(pipeline, threshold, category_ids)
