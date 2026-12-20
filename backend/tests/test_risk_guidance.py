"""Tests for the model-based risk category, the separate rule-based review flag, and safety guidance.

Run from the backend/ folder:   python -m pytest -v tests/test_risk_guidance.py
"""
import pytest

from app import guidance, risk, scam_rules

T = 0.4712


@pytest.mark.parametrize("p, level", [(0.0, "low"), (0.1999, "low"), (0.20, "uncertain"), (0.30, "uncertain"),
                                      (0.47119, "uncertain"), (T, "high"), (0.9, "high"), (1.0, "high")])
def test_band_boundaries(p, level):
    assert risk.risk_level(p, T) == level


@pytest.mark.parametrize("p", [i / 200 for i in range(201)])
def test_risk_level_never_contradicts_the_binary_label(p):
    is_fraud = p >= T                                        # the existing rule in ModelService.predict
    result = {"fraud_probability": p, "threshold": T, "label": "fraudulent" if is_fraud else "genuine"}
    assert (risk.assess_risk(result)["level"] == "high") == is_fraud


def test_assess_risk_is_model_only_and_does_not_change_the_result():
    result = {"label": "genuine", "is_fraudulent": False, "fraud_probability": 0.05, "confidence": 0.95,
              "threshold": T, "model_version": "v"}
    before = dict(result)
    out = risk.assess_risk(result)
    assert result == before
    assert out["source"] == "model" and out["level"] == "low" and out["bands"] == {"low_below": 0.20, "high_from": T}


def test_invalid_threshold_is_rejected():
    with pytest.raises(ValueError):
        risk.risk_level(0.5, 0.1)


def test_manual_review_flag_comes_only_from_serious_rules():
    serious = scam_rules.check_posting({"description": "Pay a registration fee."})
    medium = scam_rules.check_posting({"description": "Contact us on WhatsApp."})
    none = scam_rules.check_posting({"description": "Build backend services."})
    assert risk.manual_review_flag(serious) == {"recommended": True, "source": "rule", "reason": risk.manual_review_flag(serious)["reason"]}
    assert "independent of the model" in risk.manual_review_flag(serious)["reason"]
    assert risk.manual_review_flag(medium)["recommended"] is False
    assert risk.manual_review_flag(none) == {"recommended": False, "source": "rule", "reason": None}


def test_every_warning_category_and_risk_level_has_guidance():
    assert set(guidance.BY_CATEGORY) == set(scam_rules.CATEGORIES)
    assert set(guidance.BY_RISK) == set(risk.LEVELS)
    for item in [*guidance.BY_CATEGORY.values(), *guidance.BY_RISK.values(), *guidance.GENERAL]:
        assert item["title"] and item["text"] and item["sources"]
        assert all(s in guidance.SOURCES for s in item["sources"])


def test_guidance_follows_warnings_then_risk_then_general():
    g = guidance.build_guidance("uncertain", ["payment_request", "contact_method", "payment_request"])
    triggers = [(i["trigger"], i["category"]) for i in g["items"]]
    assert triggers[:3] == [("rule", "payment_request"), ("rule", "contact_method"), ("risk", "uncertain")]
    assert all(t == "general" for t, _ in triggers[3:]) and len(triggers) == 3 + len(guidance.GENERAL)


def test_guidance_without_warnings_still_gives_risk_and_general_advice():
    g = guidance.build_guidance("low", [])
    assert [i["trigger"] for i in g["items"]][0] == "risk"
    assert "does not state that this posting is a scam" in g["note"]
