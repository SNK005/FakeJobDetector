"""Risk category from the MODEL's fraud probability only, plus a SEPARATE rule-based review flag.

Approved bands (fixed before evaluation; not tuned on the test set):
    High                       probability >= decision threshold (0.4712, the existing binary cut-off)
    Manual Review / Uncertain  0.20 <= probability < threshold
    Low                        probability < 0.20
Because "High" starts exactly at the model's threshold, the risk level never contradicts the existing
binary label (fraudulent <=> High). Rule-based warnings never change the label or the risk level;
they can only set the separate `manual_review_recommended` flag.
"""
from __future__ import annotations

LOW_UPPER = 0.20
RISK_VERSION = "risk-v1"

LEVELS = {
    "low": {"label": "Low risk",
            "description": "The model's fraud probability is below 20%. This is not a guarantee: the model "
                           "misses some fraudulent postings, so still check the employer."},
    "uncertain": {"label": "Manual review / Uncertain",
                  "description": "The model's fraud probability is between 20% and the decision threshold. The "
                                 "posting is labelled genuine, but the model is not confident. Review it carefully."},
    "high": {"label": "High risk",
             "description": "The model's fraud probability is at or above the decision threshold, so the posting "
                            "is labelled fraudulent. Treat it with strong caution."},
}


def risk_level(probability: float, threshold: float) -> str:
    if not 0.0 <= LOW_UPPER < threshold <= 1.0:
        raise ValueError("expected 0 <= 0.20 < threshold <= 1")
    if probability >= threshold:
        return "high"
    return "uncertain" if probability >= LOW_UPPER else "low"


def assess_risk(result: dict) -> dict:
    """Risk category for one prediction result (the dict returned by ModelService.predict)."""
    p, t = float(result["fraud_probability"]), float(result["threshold"])
    level = risk_level(p, t)
    return {"level": level, "label": LEVELS[level]["label"], "description": LEVELS[level]["description"],
            "source": "model", "probability": p,
            "bands": {"low_below": LOW_UPPER, "high_from": t}, "version": RISK_VERSION}


def manual_review_flag(rule_result: dict) -> dict:
    """Separate flag from rule-based warnings (high severity only). Does not affect the model outputs."""
    n_high = int(rule_result.get("n_high", 0))
    return {"recommended": n_high > 0, "source": "rule",
            "reason": (f"{n_high} serious rule-based warning sign{'s' if n_high != 1 else ''} found in the text. "
                       "This is independent of the model's prediction." if n_high else None)}
