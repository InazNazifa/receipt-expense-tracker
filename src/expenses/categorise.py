"""Give every transaction a category, a confidence and a source (AC12, AC13), and turn a
user's correction into a rule for next time (AC16, AC17).

Order (first match wins):
1. the user's own merchant rule   -> confidence 1.0, source 'user'
2. built-in keyword rule (seed)   -> confidence 0.9, source 'rule'
3. model, if one is passed (model.py, AC15)   -> its probability, source 'model'
4. nothing matched                -> 'Other', confidence 0.0, source 'rule', needs review
"""

import re
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass

from expenses import db

USER_RULE_CONFIDENCE = 1.0
KEYWORD_RULE_CONFIDENCE = 0.9
OTHER_CATEGORY_ID = 10  # fixed id in sql/schema.sql

# A model takes the normalised merchant text and returns (category_id, confidence), or None
# when it is not sure enough. model.load_model() supplies the shipped one (AC15).
Model = Callable[[str], tuple[int, float] | None]


@dataclass
class Result:
    category_id: int
    confidence: float
    source: str  # 'user', 'rule' or 'model'
    needs_review: bool


def normalise(text: str) -> str:
    """Lower-case (casefold) and collapse spaces, so rules ignore case and spacing."""
    return " ".join(text.casefold().split())


def rule_pattern_for(merchant: str) -> str:
    """The pattern saved for a user's correction: the normalised merchant without a trailing
    bank reference number ('... REF123456'), which changes on every statement line."""
    return re.sub(r"\s+ref\d+$", "", normalise(merchant))


def matches(pattern: str, text: str) -> bool:
    """True if `pattern` appears in `text` as whole words: 'rest' matches 'rest selera'
    but not 'restu' or 'interest'. Both are already normalised."""
    return re.search(rf"(?<!\w){re.escape(pattern)}(?!\w)", text) is not None


def sorted_rules(rows: list[sqlite3.Row]) -> list[tuple[str, int]]:
    """Longest pattern first, so a specific phrase ('stesen minyak') beats a single word."""
    return sorted(((r["pattern"], r["category_id"]) for r in rows),
                  key=lambda rule: (-len(rule[0]), rule[0]))


def first_match(rules: list[tuple[str, int]], text: str) -> int | None:
    for pattern, category_id in rules:
        if matches(pattern, text):
            return category_id
    return None


def choose_category(
    merchant: str,
    user_rules: list[tuple[str, int]],
    keyword_rules: list[tuple[str, int]],
    model: Model | None = None,
) -> Result:
    """Pure decision, no database: used by the importer and by scripts/evaluate_rules.py."""
    text = normalise(merchant)
    category_id = first_match(user_rules, text)
    if category_id is not None:
        return Result(category_id, USER_RULE_CONFIDENCE, "user", False)
    category_id = first_match(keyword_rules, text)
    if category_id is not None:
        return Result(category_id, KEYWORD_RULE_CONFIDENCE, "rule", False)
    if model is not None:  # the model's slot: after keyword rules, before "Other"
        guess = model(text)
        if guess is not None:
            return Result(guess[0], guess[1], "model", False)
    return Result(OTHER_CATEGORY_ID, 0.0, "rule", True)


def load_rules(conn: sqlite3.Connection) -> tuple[list[tuple[str, int]], list[tuple[str, int]]]:
    """(user rules, keyword rules), each longest pattern first."""
    return (sorted_rules(db.fetch_rules(conn, "user")),
            sorted_rules(db.fetch_rules(conn, "seed")))


def categorise_transaction(
    conn: sqlite3.Connection, txn: db.Transaction, model: Model | None = None
) -> db.Transaction:
    """The importer's `categorise` hook: fill in the category fields before saving."""
    # ponytail: reloads the rules for every row (two small queries); fine for a statement of a
    # few hundred rows (AC7 measures it). Load once per import if files get much bigger.
    user_rules, keyword_rules = load_rules(conn)
    result = choose_category(txn.merchant, user_rules, keyword_rules, model)
    txn.category_id = result.category_id
    txn.confidence = result.confidence
    txn.category_source = result.source
    txn.needs_review = result.needs_review
    return txn


def correct_category(conn: sqlite3.Connection, txn_id: int, category: str) -> None:
    """The user changes a transaction's category (AC16). The row gets confidence 1.0 and
    source 'user', and a user rule is saved for its merchant so future imports of that
    merchant get the same category, ahead of any keyword rule or model (AC17)."""
    category_id = db.category_ids(conn).get(category)
    if category_id is None:
        raise ValueError(f"Unknown category {category!r}.")
    row = db.fetch_transaction(conn, txn_id)
    if row is None:
        raise ValueError(f"No transaction with id {txn_id}.")
    with conn:  # the row and the rule change together, or not at all
        db.set_user_category(conn, txn_id, category_id)
        db.save_user_rule(conn, rule_pattern_for(row["merchant"]), category_id)
