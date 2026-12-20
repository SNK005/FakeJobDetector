"""Exact explanation of one prediction of the saved calibrated linear SVM (read-only).

How the saved model turns a posting into a probability
------------------------------------------------------
The classifier is a CalibratedClassifierCV (method "sigmoid") holding K = 3 calibrated LinearSVC
models. For one preprocessed posting x (a sparse vector of 55,599 features), model k computes

    decision_k(x)  = w_k . x + c_k                          (LinearSVC decision function)
    z_k(x)         = -(a_k * decision_k(x) + b_k)           (Platt/sigmoid calibration, a_k < 0)
    p_k(x)         = 1 / (1 + exp(-z_k(x)))

and the reported fraud probability is the average p(x) = (p_1 + p_2 + p_3) / 3.

What is explained
-----------------
z_k is linear in x, so the AVERAGED CALIBRATED SCORE  s(x) = (z_1 + z_2 + z_3) / 3  splits exactly into

    s(x) = base + sum_j contribution_j,    contribution_j = mean_k(-a_k * w_kj) * x_j
                                           base           = mean_k(-(a_k * c_k + b_k))

Every number here comes from the saved model's own coefficients; nothing is approximated or refitted.
Limitations (stated in the API output and the UI):
  * The probability is an average of three sigmoids, not sigmoid(s). Contributions are therefore in
    MODEL-SCORE units; they are not percentage points of probability, and they cannot be converted
    into them one feature at a time.
  * A feature whose value is 0 contributes nothing. A 0/1 flag that is OFF (e.g. "has company logo" =
    0) never appears as a reason; its effect is part of the base score.
  * Numeric features (text lengths, salary) are standardised, so they contribute even when the field is
    empty (missing values are filled with the training median before scaling).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy.special import expit

from pipeline import config

EXPLANATION_METHOD = "exact_linear_contributions_of_averaged_calibrated_svm_scores"
DEFAULT_TOP_N = 8

LIMITATIONS = [
    "Contributions are in model-score units (the averaged calibrated score of the three linear SVMs). "
    "They are not percentage points of probability.",
    "The fraud probability is the average of three calibrated sigmoids, so it cannot be split exactly "
    "into per-feature probability changes.",
    "Features that are absent (value 0), such as a missing company logo, contribute nothing directly; "
    "their effect is included in the base score.",
    "This shows what the model learned from the training data, which can include dataset shortcuts "
    "(for example particular locations). It does not prove that a posting is or is not fraudulent.",
]

_BLOCK_NAMES = {"text": "Posting text", "title": "Job title", "cat": "Category field", "salary": "Salary",
                "counts": "Text length / placeholders", "flags": "Posting structure"}
_CAT_LABELS = {"employment_type": "Employment type", "required_experience": "Required experience",
               "required_education": "Required education", "function": "Job function", "industry": "Industry",
               "salary_status": "Salary format", "country": "Location country", "department": "Department",
               "state": "Location state/region", "city": "Location city"}
_COUNT_LABELS = {"len_title": "Title length", "len_company_profile": "Company profile length",
                 "len_description": "Description length", "len_requirements": "Requirements length",
                 "len_benefits": "Benefits length", "n_url_placeholders": "Number of links",
                 "n_email_placeholders": "Number of email addresses", "n_phone_placeholders": "Number of phone numbers"}
_SALARY_LABELS = {"log10_salary_mid": "Salary level", "log10_range_ratio": "Salary range width"}
_FLAG_LABELS = {"telecommuting": "Marked as remote / telecommuting", "has_company_logo": "Company logo present",
                "has_questions": "Screening questions present", "has_salary": "Salary given"}
_FIELD_NAMES = {"company_profile": "company profile", "requirements": "requirements", "benefits": "benefits",
                "location": "location", "department": "department", "salary_range": "salary range",
                "description": "description", "title": "title", "employment_type": "employment type",
                "required_experience": "required experience", "required_education": "required education",
                "industry": "industry", "function": "job function"}


# ----------------------------------------------------------------------------- model parts
def calibrated_linear_parts(classifier) -> list[dict]:
    """(w_k, c_k, a_k, b_k) of every calibrated LinearSVC inside the saved CalibratedClassifierCV.
    Raises if the model is not the expected structure, so a scikit-learn upgrade fails loudly."""
    if getattr(classifier, "method", None) != "sigmoid" or not hasattr(classifier, "calibrated_classifiers_"):
        raise TypeError("explanations need a sigmoid-calibrated CalibratedClassifierCV")
    parts = []
    for cc in classifier.calibrated_classifiers_:
        est = getattr(cc, "estimator", None)
        if est is None or not hasattr(est, "coef_") or len(cc.calibrators) != 1:
            raise TypeError("explanations need binary linear base estimators with one calibrator each")
        cal = cc.calibrators[0]
        parts.append({"w": np.asarray(est.coef_, dtype=float).ravel(), "c": float(np.ravel(est.intercept_)[0]),
                      "a": float(cal.a_), "b": float(cal.b_)})
    return parts


def combined_weights(parts: list[dict]) -> tuple[np.ndarray, float]:
    """Weights and base of the averaged calibrated score s(x) = base + W . x."""
    W = np.mean([-p["a"] * p["w"] for p in parts], axis=0)
    base = float(np.mean([-(p["a"] * p["c"] + p["b"]) for p in parts]))
    return W, base


# ----------------------------------------------------------------------------- plain-language labels
def _cat_split(rest: str) -> tuple[str, str]:
    for col in sorted(config.CAT_FEATURES, key=len, reverse=True):
        if rest.startswith(col + "_"):
            return col, rest[len(col) + 1:]
    return rest, ""


def feature_label(name: str, x_value: float, cleaned: dict | None = None) -> str:
    """Readable description of one preprocessed feature as it applies to this posting."""
    block, _, rest = name.partition("__")
    if block == "text":
        return f'Words "{rest}" in the posting text'
    if block == "title":
        return f'Words "{rest}" in the job title'
    if block == "cat":
        col, value = _cat_split(rest)
        if value == "infrequent_sklearn":
            value = "a rare value (seen in fewer than 10 training postings)"
        return f"{_CAT_LABELS.get(col, col)}: {value}"
    if block == "flags":
        if rest.startswith("is_missing_"):
            field = rest[len("is_missing_"):]
            return f"No {_FIELD_NAMES.get(field, field.replace('_', ' '))} given"
        return _FLAG_LABELS.get(rest, rest.replace("_", " "))
    if block in ("counts", "salary"):
        label = (_COUNT_LABELS if block == "counts" else _SALARY_LABELS).get(rest, rest.replace("_", " "))
        raw = None if cleaned is None else cleaned.get(rest)
        if block == "salary" and (raw is None or (isinstance(raw, float) and math.isnan(raw))):
            return f"{label}: not given (training median used)"
        if x_value == 0:
            return f"{label}: about the training average"
        return f"{label}: {'above' if x_value > 0 else 'below'} the training average"
    return name


# ----------------------------------------------------------------------------- explanation
def contributions(pipeline, inputs: pd.DataFrame) -> dict:
    """Raw (unrounded) decomposition for ONE row. Used by explain() and by the exactness tests."""
    pre = pipeline.named_steps["preprocess"]
    parts = calibrated_linear_parts(pipeline.named_steps["classifier"])
    X = pre.transform(inputs).tocsr()
    if X.shape[0] != 1:
        raise ValueError("explain one posting at a time")
    W, base = combined_weights(parts)
    idx, vals = X.indices, X.data.astype(float)
    contrib = W[idx] * vals
    decisions = [float((X @ p["w"])[0]) + p["c"] for p in parts]
    z = [-(p["a"] * d + p["b"]) for p, d in zip(parts, decisions)]
    probs = [float(expit(v)) for v in z]
    return {"names": pre.get_feature_names_out(), "indices": idx, "values": vals, "contributions": contrib,
            "base": base, "score": base + float(contrib.sum()), "decisions": decisions, "calibrated_scores": z,
            "model_probabilities": probs, "probability": float(np.mean(probs)), "parts": parts}


def explain(pipeline, inputs: pd.DataFrame, cleaned_row: dict | None = None, top_n: int = DEFAULT_TOP_N) -> dict:
    """JSON-friendly explanation: the strongest contributions towards each class, the rest summed,
    and per-model scores so the reconstruction can be checked."""
    raw = contributions(pipeline, inputs)
    names, idx, vals, contrib = raw["names"], raw["indices"], raw["values"], raw["contributions"]

    def item(pos: int) -> dict:
        name = str(names[idx[pos]])
        return {"feature": name, "label": feature_label(name, float(vals[pos]), cleaned_row),
                "block": _BLOCK_NAMES.get(name.split("__", 1)[0], name.split("__", 1)[0]),
                "value": round(float(vals[pos]), 6), "contribution": round(float(contrib[pos]), 6)}

    order = np.argsort(-contrib, kind="stable")
    up = [int(i) for i in order if contrib[i] > 0][:top_n]
    down = [int(i) for i in order[::-1] if contrib[i] < 0][:top_n]
    shown = set(up) | set(down)
    other = float(sum(contrib[i] for i in range(len(contrib)) if i not in shown))
    return {
        "method": EXPLANATION_METHOD,
        "score_units": "averaged calibrated model score (not probability)",
        "base_score": round(raw["base"], 6),
        "total_score": round(raw["score"], 6),
        "other_features_contribution": round(other, 6),
        "n_active_features": int(len(idx)),
        "towards_fraudulent": [item(i) for i in up],
        "towards_genuine": [item(i) for i in down],
        "models": [{"decision": round(d, 6), "calibrated_score": round(s, 6), "probability": round(p, 6)}
                   for d, s, p in zip(raw["decisions"], raw["calibrated_scores"], raw["model_probabilities"])],
        "probability_from_models": round(raw["probability"], 6),
        "limitations": LIMITATIONS,
    }
