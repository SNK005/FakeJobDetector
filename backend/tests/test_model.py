"""Tests for Phase 3: model selection (pipeline/model.py) and evaluation (pipeline/evaluate.py).

Run from the backend/ folder:   python -m pytest -v
"""
import json

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import roc_auc_score

from pipeline import config, model as model_mod
from pipeline.evaluate import best_f1_threshold, classification_metrics, roc_points, run_evaluate
from pipeline.features import feature_inputs, load_train_test
from pipeline.model import (candidate_models, check_training_only, cv_folds, run_cv, run_model, select_model,
                            summarise_cv)
from test_features import make_rows

FAST = ["logreg_unweighted", "logreg_balanced_c1"]          # quick candidates for synthetic runs


def make_model_rows():
    """Synthetic rows (see test_features.make_rows) with fraud spread over all folds and a
    learnable text signal ('scamword' in most fraud rows, a few genuine rows too)."""
    df, splits = make_rows()
    i = np.arange(len(df))
    df[config.TARGET] = (i % 7 == 0).astype(int)
    signal = ((df[config.TARGET] == 1) & (i % 5 != 0)) | (i % 23 == 1)
    df.loc[signal, "text_combined"] = df.loc[signal, "text_combined"] + " scamword"
    return df, splits


@pytest.fixture
def files(tmp_path):
    df, splits = make_model_rows()
    df.to_csv(tmp_path / "clean.csv", index=False)
    splits.to_csv(tmp_path / "splits.csv", index=False)
    return tmp_path


def fast_candidates():
    return {k: v for k, v in candidate_models().items() if k in FAST}


def run_model_on(folder, sub="out"):
    out = folder / sub
    return run_model(folder / "clean.csv", folder / "splits.csv", out / "model.joblib", out / "cv.json",
                     candidates=fast_candidates())


# ----------------------------------------------------------------------------- metric helpers
def test_classification_metrics_hand_computed():
    m = classification_metrics([0, 0, 1, 1, 1], [0.2, 0.6, 0.7, 0.4, 0.9], 0.5)
    cm = m["confusion_matrix"]
    assert (cm["tn"], cm["fp"], cm["fn"], cm["tp"]) == (1, 1, 1, 2)
    assert cm["matrix"] == [[1, 1], [1, 2]]
    assert m["accuracy"] == pytest.approx(0.6)
    assert m["precision"] == pytest.approx(2 / 3) and m["recall"] == pytest.approx(2 / 3)
    assert m["f1"] == pytest.approx(2 / 3)


def test_threshold_is_inclusive_and_zero_division_is_safe():
    assert classification_metrics([0, 1], [0.3, 0.5], 0.5)["confusion_matrix"]["tp"] == 1    # score == threshold
    m = classification_metrics([0, 1, 1], [0.1, 0.2, 0.3], 0.9)                           # nothing predicted fraud
    assert m["precision"] == 0.0 and m["recall"] == 0.0 and m["f1"] == 0.0
    assert classification_metrics([0, 0], [0.1, 0.2], 0.5)["roc_auc"] is None              # one class only


def test_best_f1_threshold():
    t, f1 = best_f1_threshold([0, 0, 1, 1], [0.1, 0.4, 0.35, 0.8])
    assert t == pytest.approx(0.35) and f1 == pytest.approx(0.8)


def test_roc_points_for_the_frontend():
    rng = np.random.default_rng(1)
    y = rng.integers(0, 2, 1000)
    s = rng.random(1000) + y * 0.3
    r = roc_points(y, s, max_points=50)
    assert len(r["fpr"]) == len(r["tpr"]) == len(r["thresholds"]) <= 50
    assert (r["fpr"][0], r["tpr"][0]) == (0.0, 0.0) and (r["fpr"][-1], r["tpr"][-1]) == (1.0, 1.0)
    assert np.all(np.diff(r["fpr"]) >= 0) and np.all(np.diff(r["tpr"]) >= 0)
    assert r["auc"] == pytest.approx(roc_auc_score(y, s))
    assert r["thresholds"][0] is None                                     # +inf is not valid JSON
    json.dumps(r)


# ----------------------------------------------------------------------------- candidates and selection rule
def test_candidates_handle_imbalance_and_give_probabilities():
    c = candidate_models()
    assert len(c) >= 4 and len(set(c)) == len(c)
    weighted = [n for n, (_, est) in c.items() if "balanced" in str(est.get_params())]
    assert len(weighted) >= len(c) - 1                                   # all except the unweighted baseline
    assert all(hasattr(est, "predict_proba") for _, est in c.values())


def test_select_model_rule():
    s = lambda f1, ap: {"oof": {"f1": f1, "pr_auc": ap}}
    assert select_model({"a": s(0.7, 0.5), "b": s(0.8, 0.1)}) == "b"     # highest F1 wins
    assert select_model({"a": s(0.8, 0.5), "b": s(0.8, 0.6)}) == "b"     # tie -> PR-AUC
    assert select_model({"b": s(0.8, 0.6), "a": s(0.8, 0.6)}) == "a"     # full tie -> name


# ----------------------------------------------------------------------------- fold 3 is never used for selection
def test_model_selection_refuses_held_out_rows(files):
    train, test = load_train_test(files / "clean.csv", files / "splits.csv")
    check_training_only(train)
    assert cv_folds(train) == [0, 1, 2, 4]
    with pytest.raises(ValueError, match="Held-out fold 3"):
        check_training_only(pd.concat([train, test.iloc[[0]]]))
    with pytest.raises(ValueError, match="Held-out fold 3"):
        run_cv(pd.concat([train, test]), fast_candidates())


def test_every_fold_fits_bounds_and_preprocessor_on_its_training_portion_only(files, monkeypatch):
    train, test = load_train_test(files / "clean.csv", files / "splits.csv")
    calls = {"bounds": [], "preprocessor": []}
    real_bounds, real_fit = model_mod.fit_iqr_bounds, model_mod.fit_preprocessor
    monkeypatch.setattr(model_mod, "fit_iqr_bounds",
                        lambda df, *a, **k: calls["bounds"].append(set(df[config.ID_COL])) or real_bounds(df, *a, **k))
    monkeypatch.setattr(model_mod, "fit_preprocessor",
                        lambda df: calls["preprocessor"].append(set(df[config.ID_COL])) or real_fit(df))
    run_cv(train, fast_candidates())
    assert len(calls["bounds"]) == len(calls["preprocessor"]) == 4       # one fresh fit per fold
    test_ids = set(test[config.ID_COL])
    for v, b_ids, p_ids in zip([0, 1, 2, 4], calls["bounds"], calls["preprocessor"]):
        val_ids = set(train.loc[train.company_fold == v, config.ID_COL])
        assert b_ids == set(train[config.ID_COL]) - val_ids              # bounds: the fold's training portion
        assert p_ids < b_ids                                             # preprocessor: same portion minus outliers
        assert not (b_ids | p_ids) & val_ids and not (b_ids | p_ids) & test_ids


def test_out_of_fold_scores_cover_every_training_row_once(files):
    train, _ = load_train_test(files / "clean.csv", files / "splits.csv")
    oof, info = run_cv(train, fast_candidates())
    assert oof[config.ID_COL].is_unique and set(oof[config.ID_COL]) == set(train[config.ID_COL])
    assert not oof[FAST].isna().any().any()
    assert {1, 3, 5} <= set(oof[config.ID_COL])          # training outliers are still SCORED when validating
    assert sum(f["validation_rows"] for f in info) == len(train)
    assert all(0 <= v <= 1 for v in oof[FAST].to_numpy().ravel())


def test_selection_ignores_the_test_rows_completely(files):
    a = run_model_on(files, "a")
    df, splits = make_model_rows()
    test = splits.split_primary == "test"
    df.loc[test, config.TARGET] = 1 - df.loc[test, config.TARGET]       # flip every test label
    df.loc[test, "text_combined"] = "totally different words"
    df.loc[test, "log10_salary_mid"] = 50.0
    df.to_csv(files / "clean.csv", index=False)
    b = run_model_on(files, "b")
    assert a["selected"] == b["selected"]
    assert a["bundle"]["threshold"] == b["bundle"]["threshold"]
    assert a["bundle"]["cv_summary"] == b["bundle"]["cv_summary"]
    assert a["bundle"]["fit_job_ids_sha256"] == b["bundle"]["fit_job_ids_sha256"]
    pd.testing.assert_frame_equal(a["oof"], b["oof"])


def test_cv_is_reproducible(files):
    train, _ = load_train_test(files / "clean.csv", files / "splits.csv")
    pd.testing.assert_frame_equal(run_cv(train, fast_candidates())[0], run_cv(train, fast_candidates())[0])


# ----------------------------------------------------------------------------- final model and evaluation
def test_final_model_is_refitted_on_all_training_rows_and_saved(files):
    r = run_model_on(files)
    bundle = joblib.load(files / "out" / "model.joblib")
    train, test = load_train_test(files / "clean.csv", files / "splits.csv")
    assert set(bundle["fit_job_ids"]) == set(train[config.ID_COL]) - {1, 3, 5}     # all training minus outliers
    assert not set(bundle["fit_job_ids"]) & set(test[config.ID_COL])
    assert bundle["model_name"] == r["selected"] in FAST
    assert bundle["threshold"] == r["summary"][r["selected"]]["threshold"]
    p = bundle["pipeline"].predict_proba(feature_inputs(test))[:, 1]
    assert p.shape == (len(test),) and np.all((p >= 0) & (p <= 1))
    cv = json.loads((files / "out" / "cv.json").read_text())
    assert cv["cv_folds"] == [0, 1, 2, 4] and cv["held_out_fold_untouched"] == 3


def test_evaluate_once_on_the_held_out_fold(files):
    run_model_on(files)
    m = run_evaluate(files / "out" / "model.joblib", files / "clean.csv", files / "splits.csv",
                     files / "out" / "metrics.json", files / "out" / "pred.csv")
    _, test = load_train_test(files / "clean.csv", files / "splits.csv")
    assert m["test_set"]["rows"] == len(test) and m["test_set"]["fold"] == 3
    cm = m["metrics"]["confusion_matrix"]
    assert cm["tn"] + cm["fp"] + cm["fn"] + cm["tp"] == len(test)
    assert cm["tp"] + cm["fn"] == int(test[config.TARGET].sum())
    for k in ["accuracy", "precision", "recall", "f1", "roc_auc"]:
        assert 0 <= m["metrics"][k] <= 1
    assert m["roc_curve"]["fpr"][0] == 0.0 and m["roc_curve"]["tpr"][-1] == 1.0
    saved = json.loads((files / "out" / "metrics.json").read_text())
    assert saved["metrics"]["f1"] == m["metrics"]["f1"]
    pred = pd.read_csv(files / "out" / "pred.csv")
    assert len(pred) == len(test) and set(pred[config.ID_COL]) == set(test[config.ID_COL])


def test_evaluate_refuses_a_model_that_saw_test_rows(files):
    run_model_on(files)
    bundle = joblib.load(files / "out" / "model.joblib")
    _, test = load_train_test(files / "clean.csv", files / "splits.csv")
    bundle["fit_job_ids"] = bundle["fit_job_ids"] + [int(test[config.ID_COL].iloc[0])]
    joblib.dump(bundle, files / "out" / "bad.joblib")
    with pytest.raises(ValueError, match="Leakage"):
        run_evaluate(files / "out" / "bad.joblib", files / "clean.csv", files / "splits.csv",
                     files / "out" / "m.json", files / "out" / "p.csv")


# ----------------------------------------------------------------------------- the real artifacts (if built)
@pytest.mark.skipif(not (config.METRICS_JSON.exists() and config.MODEL_JOBLIB.exists() and config.CV_RESULTS_JSON.exists()),
                    reason="Phase 3 artifacts not built yet (run pipeline.model and pipeline.evaluate)")
def test_real_artifacts_are_consistent_and_leak_free():
    metrics = json.loads(config.METRICS_JSON.read_text())
    cv = json.loads(config.CV_RESULTS_JSON.read_text())
    bundle = joblib.load(config.MODEL_JOBLIB)
    splits = pd.read_csv(config.SPLITS_CSV)
    test_ids = set(splits.loc[splits.split_primary == "test", config.ID_COL])
    train_ids = set(splits.loc[splits.split_primary == "train", config.ID_COL])
    assert metrics["test_set"]["rows"] == len(test_ids) == 3_519
    assert sum(metrics["metrics"]["confusion_matrix"][k] for k in ["tn", "fp", "fn", "tp"]) == 3_519
    assert not set(bundle["fit_job_ids"]) & test_ids and set(bundle["fit_job_ids"]) <= train_ids
    assert cv["cv_folds"] == [0, 1, 2, 4] and sum(f["validation_rows"] for f in cv["folds"]) == 14_080
    assert metrics["model_version"] == bundle["model_version"] and metrics["threshold"]["value"] == bundle["threshold"]
    assert cv["selected_model"] == bundle["model_name"]
