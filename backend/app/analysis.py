"""Builds the stored `analysis` of one prediction from four SEPARATE parts:

    explanation     model evidence: exact contributions from the saved calibrated linear SVM (app/explain.py)
    risk            risk category from the model's probability only (app/risk.py)
    warnings        rule-based warning signs, independent of the model (app/scam_rules.py)
    manual_review   separate flag from serious rule-based warnings (app/risk.py)
    guidance        safety advice selected from the warnings and the risk level (app/guidance.py)

The prediction `result` is computed before this and is never modified here.
"""
from __future__ import annotations

import logging

from app.guidance import build_guidance
from app.risk import assess_risk, manual_review_flag
from app.scam_rules import check_posting

log = logging.getLogger("app.analysis")
ANALYSIS_VERSION = "analysis-v1"
PROBABILITY_TOLERANCE = 1e-5


def build_analysis(model, posting: dict, result: dict) -> dict:
    """`model` is the loaded ModelService; `result` is what model.predict(posting) returned."""
    rules = check_posting(posting)
    risk = assess_risk(result)
    explanation = None
    try:
        explanation = model.explain(posting)
        gap = abs(explanation["probability_from_models"] - float(result["fraud_probability"]))
        if gap > PROBABILITY_TOLERANCE:
            raise ValueError(f"explanation does not reproduce the prediction (difference {gap:.2e})")
    except Exception:                                    # never show an explanation we cannot vouch for
        log.exception("Model explanation failed; the prediction is returned without it")
        explanation = None
    return {
        "analysis_version": ANALYSIS_VERSION,
        "risk": risk,
        "manual_review": manual_review_flag(rules),
        "explanation": explanation,
        "warnings": rules,
        "guidance": build_guidance(risk["level"], [w["category"] for w in rules["warnings"]]),
    }
