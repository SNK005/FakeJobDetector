"""Stage 4: model comparison, selection and final training (Phase 3).

1. Training rows only (split_primary "train" = CV folds 0, 1, 2, 4). Fold 3 is refused here.
2. 4-fold group-aware cross-validation over those folds. Inside EVERY fold:
   - IQR bounds are refitted on that fold's training portion, and its outliers are removed from
     that portion only (validation rows are never removed or changed);
   - a fresh preprocessor (TF-IDF, one-hot, imputation, log1p, scaling) is fitted on that same
     portion only, without the label;
   - every candidate model is trained on that portion and scores the validation fold.
   Because the folds come from StratifiedGroupKFold on duplicate + company groups, each validation
   fold contains only companies/duplicates unseen in its training portion.
3. Every training row gets exactly one out-of-fold score per model. Per model, the decision
   threshold that maximises fraud-class F1 on those out-of-fold scores is chosen; the model with
   the highest out-of-fold fraud F1 (tie-break PR-AUC) is selected.
4. The selected model is refitted on ALL training rows (outliers removed with bounds from all
   training rows, fresh preprocessor) and saved with joblib together with the preprocessor, the
   threshold, the IQR bounds and the CV summary. Fold 3 is evaluated afterwards, once, by evaluate.py.

Imbalance (4.9% fraud): class weights ("balanced") in the candidate models, threshold tuning,
and selection on fraud-class F1 / PR-AUC instead of accuracy.

Run from the backend/ folder (after split):   python -m pipeline.model
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from pipeline import config
from pipeline.evaluate import best_f1_threshold, classification_metrics
from pipeline.features import (feature_inputs, fit_iqr_bounds, fit_preprocessor, ids_fingerprint,
                               load_train_test, remove_train_outliers)

log = config.get_logger("model")


# ----------------------------------------------------------------------------- candidates
def candidate_models(seed: int = config.RANDOM_SEED) -> dict[str, tuple[str, object]]:
    """name -> (description, unfitted estimator). Every estimator has predict_proba."""
    return {
        "logreg_unweighted": ("Logistic regression, C=1, no class weights (imbalance baseline)",
                              LogisticRegression(C=1.0, solver="liblinear", max_iter=2000, random_state=seed)),
        "logreg_balanced_c1": ("Logistic regression, C=1, balanced class weights",
                               LogisticRegression(C=1.0, class_weight="balanced", solver="liblinear",
                                                  max_iter=2000, random_state=seed)),
        "logreg_balanced_c10": ("Logistic regression, C=10, balanced class weights",
                                LogisticRegression(C=10.0, class_weight="balanced", solver="liblinear",
                                                   max_iter=2000, random_state=seed)),
        "linear_svm_balanced": ("Linear SVM, C=0.5, balanced class weights, sigmoid-calibrated probabilities",
                                CalibratedClassifierCV(LinearSVC(C=0.5, class_weight="balanced", max_iter=5000,
                                                                 random_state=seed),
                                                       method="sigmoid", cv=3)),
        "random_forest_balanced": ("Random forest, 300 trees, balanced-subsample class weights",
                                   RandomForestClassifier(n_estimators=300, class_weight="balanced_subsample",
                                                          n_jobs=-1, random_state=seed)),
    }


# ----------------------------------------------------------------------------- guards and folds
def check_training_only(train: pd.DataFrame) -> None:
    """Model selection must never see the held-out fold."""
    if (train.company_fold == config.PRIMARY_TEST_FOLD).any() or (train.split_primary != "train").any():
        raise ValueError(f"Held-out fold {config.PRIMARY_TEST_FOLD} rows were passed to model selection. Stopping.")


def cv_folds(train: pd.DataFrame) -> list[int]:
    check_training_only(train)
    folds = sorted(int(f) for f in train.company_fold.unique())
    if len(folds) < 2:
        raise ValueError("Cross-validation needs at least two training folds.")
    return folds


def prepare_fold(fit_part: pd.DataFrame) -> tuple[object, dict, pd.DataFrame, dict]:
    """IQR bounds + outlier removal + fresh preprocessor, all from fit_part only."""
    bounds = fit_iqr_bounds(fit_part)
    kept, _, outliers = remove_train_outliers(fit_part, bounds)
    preprocessor = fit_preprocessor(kept)
    return preprocessor, bounds, kept, outliers


# ----------------------------------------------------------------------------- cross-validation
def run_cv(train: pd.DataFrame, candidates: dict | None = None) -> tuple[pd.DataFrame, list[dict]]:
    """Out-of-fold scores for every candidate. Returns (oof table, per-fold info)."""
    candidates = candidates or candidate_models()
    folds = cv_folds(train)
    oof = pd.DataFrame({config.ID_COL: train[config.ID_COL].to_numpy(),
                        "cv_fold": train.company_fold.to_numpy(), "y": train[config.TARGET].to_numpy()})
    for name in candidates:
        oof[name] = np.nan
    info = []
    for v in folds:
        is_val = (train.company_fold == v).to_numpy()
        fit_part, val = train[~is_val], train[is_val]
        t0 = time.perf_counter()
        preprocessor, bounds, kept, outliers = prepare_fold(fit_part)
        X_fit = preprocessor.transform(feature_inputs(kept))
        X_val = preprocessor.transform(feature_inputs(val))           # validation rows unchanged, not removed
        y_fit = kept[config.TARGET].to_numpy()
        fold_info = {"validation_fold": v, "fit_rows_before_outliers": int(len(fit_part)),
                     "outliers_removed": outliers["rows_removed"], "fraud_outliers_removed": outliers["fraud_removed"],
                     "fit_rows": int(len(kept)), "validation_rows": int(len(val)),
                     "validation_fraud": int(val[config.TARGET].sum()), "n_features": int(X_fit.shape[1]),
                     "fit_job_ids_sha256": ids_fingerprint(kept[config.ID_COL]),
                     "validation_job_ids_sha256": ids_fingerprint(val[config.ID_COL]), "seconds": {}}
        for name, (_, estimator) in candidates.items():
            t1 = time.perf_counter()
            model = clone(estimator).fit(X_fit, y_fit)
            oof.loc[is_val, name] = model.predict_proba(X_val)[:, 1]
            fold_info["seconds"][name] = round(time.perf_counter() - t1, 1)
        fold_info["seconds"]["preprocessing"] = round(time.perf_counter() - t0 - sum(fold_info["seconds"].values()), 1)
        info.append(fold_info)
        log.info("CV fold %d: fit %s rows (%d outliers removed, %d fraud), validate %s rows (%d fraud), %s features",
                 v, f"{len(kept):,}", outliers["rows_removed"], outliers["fraud_removed"], f"{len(val):,}",
                 fold_info["validation_fraud"], f"{X_fit.shape[1]:,}")
    if oof[list(candidates)].isna().any().any():
        raise RuntimeError("Some training rows did not receive an out-of-fold score.")
    return oof, info


def summarise_cv(oof: pd.DataFrame, candidates: dict) -> dict:
    """Per model: tuned threshold, pooled out-of-fold metrics, and per-fold F1 at that threshold."""
    summary = {}
    for name, (description, _) in candidates.items():
        y, s = oof["y"].to_numpy(), oof[name].to_numpy()
        threshold, _ = best_f1_threshold(y, s)
        pooled = classification_metrics(y, s, threshold)
        per_fold = {int(f): classification_metrics(g["y"], g[name], threshold) for f, g in oof.groupby("cv_fold")}
        f1s = [m["f1"] for m in per_fold.values()]
        summary[name] = {
            "description": description, "threshold": threshold, "oof": pooled,
            "oof_at_0_5": classification_metrics(y, s, 0.5),
            "fold_f1": {f: m["f1"] for f, m in per_fold.items()},
            "fold_precision": {f: m["precision"] for f, m in per_fold.items()},
            "fold_recall": {f: m["recall"] for f, m in per_fold.items()},
            "fold_f1_mean": float(np.mean(f1s)), "fold_f1_std": float(np.std(f1s)),
            "fold_pr_auc": {f: m["pr_auc"] for f, m in per_fold.items()},
        }
    return summary


def select_model(summary: dict) -> str:
    """Highest pooled out-of-fold fraud F1; ties broken by PR-AUC, then by name (deterministic)."""
    return sorted(summary, key=lambda n: (-round(summary[n]["oof"]["f1"], 10),
                                          -round(summary[n]["oof"]["pr_auc"] or 0, 10), n))[0]


# ----------------------------------------------------------------------------- final model
def fit_final(train: pd.DataFrame, estimator) -> tuple[Pipeline, dict, pd.DataFrame, dict]:
    """Refit outlier bounds, preprocessor and the chosen model on ALL training rows."""
    check_training_only(train)
    preprocessor, bounds, kept, outliers = prepare_fold(train)
    model = clone(estimator).fit(preprocessor.transform(feature_inputs(kept)), kept[config.TARGET].to_numpy())
    return Pipeline([("preprocess", preprocessor), ("classifier", model)]), bounds, kept, outliers


def _compact(summary: dict) -> dict:
    """Short per-model summary stored in the bundle and metrics.json (for the report/dashboard)."""
    keys = ["accuracy", "precision", "recall", "f1", "macro_f1", "roc_auc", "pr_auc"]
    return {n: {"description": s["description"], "threshold": s["threshold"],
                **{f"oof_{k}": s["oof"][k] for k in keys},
                "fold_f1_mean": s["fold_f1_mean"], "fold_f1_std": s["fold_f1_std"]} for n, s in summary.items()}


def run_model(clean_csv: Path = config.CLEAN_CSV, splits_csv: Path = config.SPLITS_CSV,
              model_path: Path = config.MODEL_JOBLIB, cv_path: Path = config.CV_RESULTS_JSON,
              candidates: dict | None = None) -> dict:
    log.info("=== Stage 4: model selection on training folds only (fold %d untouched) ===", config.PRIMARY_TEST_FOLD)
    candidates = candidates or candidate_models()
    train, _test_unused = load_train_test(clean_csv, splits_csv)
    del _test_unused                                              # the test rows are not used in this stage
    check_training_only(train)
    log.info("Training rows: %s (%d fraud), CV folds %s; candidates: %s", f"{len(train):,}",
             int(train[config.TARGET].sum()), cv_folds(train), ", ".join(candidates))

    oof, fold_info = run_cv(train, candidates)
    summary = summarise_cv(oof, candidates)
    for name, s in sorted(summary.items(), key=lambda kv: -kv[1]["oof"]["f1"]):
        o = s["oof"]
        log.info("%-24s thr %.4f | OOF precision %.4f recall %.4f F1 %.4f | fold F1 %.4f +/- %.4f | "
                 "ROC-AUC %.4f PR-AUC %.4f | F1 at 0.5: %.4f", name, s["threshold"], o["precision"], o["recall"],
                 o["f1"], s["fold_f1_mean"], s["fold_f1_std"], o["roc_auc"], o["pr_auc"], s["oof_at_0_5"]["f1"])
    selected = select_model(summary)
    log.info("Selected: %s (highest out-of-fold fraud F1 %.4f)", selected, summary[selected]["oof"]["f1"])

    pipeline, bounds, kept, outliers = fit_final(train, candidates[selected][1])
    created = datetime.now(timezone.utc)
    bundle = {
        "pipeline": pipeline, "model_name": selected, "model_description": candidates[selected][0],
        "model_version": f"{selected}-{created:%Y%m%d%H%M%S}",
        "threshold": summary[selected]["threshold"],
        "input_columns": list(config.FEATURE_INPUT_COLS),
        "n_features": int(len(pipeline.named_steps["preprocess"].get_feature_names_out())),
        "outliers": {"strategy": config.OUTLIER_STRATEGY, "k": config.IQR_K, "bounds": bounds, **outliers},
        "fit_job_ids": kept[config.ID_COL].tolist(), "fit_job_ids_sha256": ids_fingerprint(kept[config.ID_COL]),
        "cv_summary": _compact(summary), "selection_rule": "max pooled out-of-fold fraud F1 (tie-break PR-AUC)",
        "random_seed": config.RANDOM_SEED, "sklearn_version": sklearn.__version__,
        "created_at": created.isoformat(timespec="seconds"),
    }
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, model_path, compress=3)
    cv_report = {"created_at": bundle["created_at"], "training_rows": int(len(train)),
                 "cv_folds": cv_folds(train), "held_out_fold_untouched": config.PRIMARY_TEST_FOLD,
                 "selection_rule": bundle["selection_rule"], "selected_model": selected,
                 "folds": fold_info, "models": summary,
                 "final_fit": {"rows": int(len(kept)), "outliers_removed": outliers["rows_removed"],
                               "fraud_outliers_removed": outliers["fraud_removed"], "n_features": bundle["n_features"]}}
    cv_path.parent.mkdir(parents=True, exist_ok=True)
    cv_path.write_text(json.dumps(cv_report, indent=2), encoding="utf-8")
    log.info("Final fit on all training rows: %s rows (%d outliers removed), %s features; threshold %.4f",
             f"{len(kept):,}", outliers["rows_removed"], f"{bundle['n_features']:,}", bundle["threshold"])
    log.info("Wrote %s and %s", model_path, cv_path)
    return {"bundle": bundle, "summary": summary, "oof": oof, "folds": fold_info, "selected": selected}


if __name__ == "__main__":
    run_model()
