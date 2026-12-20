"""Tests for app/explain.py: the explanation must reproduce the saved model's own numbers exactly.

Run from the backend/ folder:   python -m pytest -v tests/test_explain.py
"""
import joblib
import numpy as np
import pandas as pd
import pytest

from app import explain as ex
from app.model_service import ModelService
from pipeline import config
from pipeline.features import feature_inputs

needs_model = pytest.mark.skipif(not config.MODEL_JOBLIB.exists(), reason="Phase 3 artifacts not built")

SCAM = {"title": "Data Entry Clerk (Work From Home)",
        "description": "Earn $5000 weekly working from home. No experience needed. Send your bank details.",
        "location": "US, TX, Houston", "salary_range": "4000-5000", "employment_type": "Part-time",
        "telecommuting": True, "has_company_logo": False, "has_questions": False}
GENUINE = {"title": "Senior Software Engineer",
           "company_profile": "We are a fast-growing SaaS company building analytics tools for retailers.",
           "description": "You will design and build scalable backend services in Python and Go.",
           "requirements": "5+ years of backend development, experience with PostgreSQL and AWS.",
           "benefits": "Health insurance, 401k matching, 25 days paid vacation.",
           "location": "US, NY, New York", "employment_type": "Full-time", "industry": "Computer Software",
           "function": "Engineering", "has_company_logo": True, "has_questions": True}


@pytest.fixture(scope="module")
def svc():
    s = ModelService(config.MODEL_JOBLIB)
    s.load()
    return s


def _raw(svc, posting):
    return ex.contributions(svc.bundle["pipeline"], feature_inputs(svc.clean_posting(posting)))


@needs_model
def test_model_has_the_expected_structure(svc):
    parts = ex.calibrated_linear_parts(svc.bundle["pipeline"].named_steps["classifier"])
    assert len(parts) == 3
    n = len(svc.bundle["pipeline"].named_steps["preprocess"].get_feature_names_out())
    assert all(p["w"].shape == (n,) and p["a"] < 0 for p in parts)


@needs_model
@pytest.mark.parametrize("posting", [SCAM, GENUINE])
def test_each_inner_model_decision_is_reproduced_exactly(svc, posting):
    """Sum of w_kj * x_j + c_k equals sklearn's own LinearSVC decision_function for every inner model."""
    pipe = svc.bundle["pipeline"]
    X = pipe.named_steps["preprocess"].transform(feature_inputs(svc.clean_posting(posting)))
    raw = _raw(svc, posting)
    for cc, mine in zip(pipe.named_steps["classifier"].calibrated_classifiers_, raw["decisions"]):
        assert mine == pytest.approx(float(cc.estimator.decision_function(X)[0]), abs=1e-9)


@needs_model
@pytest.mark.parametrize("posting", [SCAM, GENUINE])
def test_contributions_add_up_to_the_averaged_calibrated_score(svc, posting):
    raw = _raw(svc, posting)
    assert raw["base"] + raw["contributions"].sum() == pytest.approx(np.mean(raw["calibrated_scores"]), abs=1e-9)


@needs_model
@pytest.mark.parametrize("posting", [SCAM, GENUINE])
def test_reconstructed_probability_equals_predict(svc, posting):
    raw = _raw(svc, posting)
    assert raw["probability"] == pytest.approx(svc.predict(posting)["fraud_probability"], abs=1e-6)
    out = svc.explain(posting)
    assert out["probability_from_models"] == pytest.approx(svc.predict(posting)["fraud_probability"], abs=1e-6)


@needs_model
@pytest.mark.skipif(not config.VALIDATED_CSV.exists(), reason="validated.csv not built")
def test_reconstruction_matches_saved_test_scores(svc):
    from pipeline.clean import load_validated
    raw = load_validated(config.VALIDATED_CSV).set_index(config.ID_COL)
    saved = pd.read_csv(config.TEST_PREDICTIONS_CSV).sample(50, random_state=7)
    for _, row in saved.iterrows():
        posting = {k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in raw.loc[int(row.job_id)].items()}
        r = _raw(svc, posting)
        assert r["probability"] == pytest.approx(row.score, abs=1e-6)
        assert r["base"] + r["contributions"].sum() == pytest.approx(np.mean(r["calibrated_scores"]), abs=1e-9)


@needs_model
def test_explanation_output_is_consistent_and_sorted(svc):
    out = svc.explain(SCAM)
    up, down = out["towards_fraudulent"], out["towards_genuine"]
    assert up and down and len(up) <= ex.DEFAULT_TOP_N and len(down) <= ex.DEFAULT_TOP_N
    assert all(i["contribution"] > 0 for i in up) and all(i["contribution"] < 0 for i in down)
    assert [i["contribution"] for i in up] == sorted([i["contribution"] for i in up], reverse=True)
    assert [i["contribution"] for i in down] == sorted([i["contribution"] for i in down])
    total = out["base_score"] + sum(i["contribution"] for i in up + down) + out["other_features_contribution"]
    assert total == pytest.approx(out["total_score"], abs=1e-4)          # displayed values are rounded to 6 dp
    assert len(out["models"]) == 3 and out["limitations"]
    assert "not probability" in out["score_units"]


@needs_model
def test_explain_does_not_change_predict(svc):
    before = svc.predict(SCAM)
    svc.explain(SCAM)
    assert svc.predict(SCAM) == before
    assert svc.bundle["threshold"] == pytest.approx(0.4712, abs=1e-4)
    assert joblib.load(config.MODEL_JOBLIB)["model_version"] == svc.bundle["model_version"]


def test_feature_labels_cover_every_block():
    assert ex.feature_label("text__bank details", 0.3) == 'Words "bank details" in the posting text'
    assert ex.feature_label("title__data entry", 0.5) == 'Words "data entry" in the job title'
    assert ex.feature_label("cat__country_MY", 1.0) == "Location country: MY"
    assert ex.feature_label("cat__required_education_Bachelor's Degree", 1.0) == "Required education: Bachelor's Degree"
    assert "rare value" in ex.feature_label("cat__industry_infrequent_sklearn", 1.0)
    assert ex.feature_label("flags__is_missing_company_profile", 1.0) == "No company profile given"
    assert ex.feature_label("flags__has_company_logo", 1.0) == "Company logo present"
    assert ex.feature_label("counts__len_description", -1.2) == "Description length: below the training average"
    assert ex.feature_label("salary__log10_salary_mid", 0.4, {"log10_salary_mid": float("nan")}).endswith("(training median used)")
