"""Tests for the rule-based warning-sign checker (app/scam_rules.py). No model is involved.

Run from the backend/ folder:   python -m pytest -v tests/test_scam_rules.py
"""
import ast
from pathlib import Path

import pytest

from app import scam_rules
from app.scam_rules import check_posting


def rules_hit(text: str, field: str = "description") -> set[str]:
    return {w["rule_id"] for w in check_posting({field: text})["warnings"]}


@pytest.mark.parametrize("text, rule", [
    ("Pay a $50 registration fee to start.", "named_fee"),
    ("A one-time training fee of 99 USD applies.", "named_fee"),
    ("There is a refundable deposit before you begin.", "upfront_payment"),
    ("You must pay a small fee for processing.", "upfront_payment"),
    ("You need to purchase a starter kit.", "purchase_required"),
    ("Send your bank details to get started.", "bank_details"),
    ("Provide your bank account and routing numbers.", "bank_details"),
    ("We pay into your bank account.", "bank_account_mention"),
    ("You will receive payments and forward the money via Western Union.", "money_transfer"),
    ("Buy gift cards for our clients.", "money_transfer"),
    ("Deposit the cheque we mail you and keep 10%.", "cheque_handling"),
    ("Please send your social security number with the application.", "identity_documents"),
    ("Attach a copy of your passport.", "identity_documents"),
    ("Contact our HR manager on WhatsApp.", "messaging_app"),
    ("Message us on Telegram for details.", "messaging_app"),
    ("Apply to hr.jobs.offer@gmail.com today.", "personal_email"),
    ("No interview required, start today.", "no_interview"),
    ("The interview will be conducted via Telegram chat.", "no_interview"),
    ("Earn $5000 weekly working from home.", "income_promise"),
    ("Guaranteed income for everyone.", "income_promise"),
])
def test_warning_signs_are_detected(text, rule):
    assert rule in rules_hit(text)


@pytest.mark.parametrize("text", [
    "We never charge recruitment fees.",
    "There is no registration fee.",
    "We do not charge any application fees.",
    "We will never ask for your bank details.",
    "Never share your bank details or social security number with anyone.",
    "Do not send money to anyone claiming to be from our company.",
    "The training fee is waived for all hires.",
    "Registration fees are not required.",
    "We don't use WhatsApp or Telegram for interviews.",
    "Zero placement fees, ever.",
])
def test_negated_mentions_are_not_warnings(text):
    result = check_posting({"description": text})
    assert result["warnings"] == [], result["warnings"]
    assert result["ignored_negated"], "the negated mention should be reported as ignored"


@pytest.mark.parametrize("text, rule", [
    ("No experience needed. Pay a $50 registration fee.", "named_fee"),
    ("No experience, just pay a registration fee.", "named_fee"),
    ("We never miss a deadline. Send your bank details.", "bank_details"),
    ("Please do not hesitate to send your bank details.", "bank_details"),
    ("There is no catch, but you must pay a registration fee.", "named_fee"),
])
def test_negation_does_not_leak_across_clauses(text, rule):
    assert rule in rules_hit(text)


def test_clean_genuine_posting_has_no_warnings():
    posting = {"title": "Senior Software Engineer",
               "company_profile": "We build analytics tools for retailers.",
               "description": "Design and build backend services in Python, review code and mentor engineers.",
               "requirements": "5+ years of backend development.",
               "benefits": "Health insurance, 401k matching, 25 days paid vacation."}
    result = check_posting(posting)
    assert result["warnings"] == [] and result["n_high"] == 0 and result["n_medium"] == 0


def test_spans_point_into_the_original_text_and_fields():
    posting = {"title": "Clerk", "description": "Hello.  Send your BANK DETAILS now.",
               "benefits": "Chat on whatsapp"}
    result = check_posting(posting)
    for w in result["warnings"]:
        assert posting[w["field"]][w["start"]:w["end"]] == w["matched_text"]
        assert w["source"] == "rule"
    assert {w["field"] for w in result["warnings"]} == {"description", "benefits"}


def test_overlapping_bank_rules_report_only_the_serious_one():
    w = check_posting({"description": "Send your bank account details."})["warnings"]
    assert [x["rule_id"] for x in w] == ["bank_details"]


def test_severity_counts_and_ordering():
    r = check_posting({"description": "Contact us on WhatsApp. Pay a registration fee."})
    assert (r["n_high"], r["n_medium"]) == (1, 1)
    assert r["warnings"][0]["severity"] == "high"


def test_missing_and_empty_fields_are_ignored():
    assert check_posting({"description": None, "title": "   "})["warnings"] == []
    assert check_posting({})["warnings"] == []


def test_every_rule_has_a_known_category_and_severity():
    for rule in scam_rules.RULES:
        assert rule.category in scam_rules.CATEGORIES and rule.severity in {"high", "medium"}
    assert len({r.id for r in scam_rules.RULES}) == len(scam_rules.RULES)


def test_rule_module_does_not_use_the_model():
    """Rules must stay independent of the ML model: no imports from the model, pipeline or sklearn."""
    tree = ast.parse(Path(scam_rules.__file__).read_text(encoding="utf-8"))
    modules = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | \
              {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not any(m and (m.startswith(("app.model", "app.explain", "pipeline", "sklearn", "joblib"))) for m in modules)
