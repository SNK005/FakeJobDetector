"""Stage 5: accuracy and performance metrics (Phase 3).

- Metric helpers (also used by model.py on out-of-fold predictions):
  accuracy, fraud-class precision / recall / F1, macro F1, confusion matrix, ROC-AUC, PR-AUC
  (average precision), ROC curve points for the frontend, and F1-optimal threshold search.
- run_evaluate(): loads the final model bundle and evaluates it ONCE on the held-out test set
  (fold 3) at the decision threshold chosen during cross-validation. Writes artifacts/metrics.json
  (later stored in MongoDB and served by GET /metrics) and artifacts/test_predictions.csv.

Run from the backend/ folder (after model):   python -m pipeline.evaluate
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (accuracy_score, average_precision_score, confusion_matrix, f1_score,
                             precision_recall_curve, precision_score, recall_score, roc_auc_score, roc_curve)

from pipeline import config
from pipeline.features import check_no_test_rows, feature_inputs, load_train_test

log = config.get_logger("evaluate")


# ----------------------------------------------------------------------------- metric helpers
def classification_metrics(y_true, scores, threshold: float) -> dict:
    """All headline metrics for one set of predictions. Positive class = fraudulent (1).
    A row is predicted fraudulent when its score is >= threshold."""
    y_true = np.asarray(y_true).astype(int)
    scores = np.asarray(scores, dtype=float)
    y_pred = (scores >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    both_classes = len(np.unique(y_true)) == 2
    return {
        "threshold": float(threshold),
        "n": int(len(y_true)), "n_fraud": int(y_true.sum()), "n_predicted_fraud": int(y_pred.sum()),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "macro_f1": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "roc_auc": float(roc_auc_score(y_true, scores)) if both_classes else None,
        "pr_auc": float(average_precision_score(y_true, scores)) if both_classes else None,
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
                             "matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
                             "labels": ["genuine (0)", "fraudulent (1)"],
                             "layout": "rows = actual, columns = predicted"},
    }


def best_f1_threshold(y_true, scores) -> tuple[float, float]:
    """The score threshold that maximises fraud-class F1 on the given predictions."""
    precision, recall, thresholds = precision_recall_curve(y_true, scores)
    p, r = precision[:-1], recall[:-1]                     # the last point has no threshold
    f1 = np.divide(2 * p * r, p + r, out=np.zeros_like(p), where=(p + r) > 0)
    i = int(np.argmax(f1))
    return float(thresholds[i]), float(f1[i])


def _thin(n: int, max_points: int) -> np.ndarray:
    if n <= max_points:
        return np.arange(n)
    return np.unique(np.linspace(0, n - 1, max_points).round().astype(int))      # keeps both ends


def roc_points(y_true, scores, max_points: int = config.ROC_MAX_POINTS) -> dict:
    """ROC curve for the frontend chart: at most max_points points, from (0, 0) to (1, 1)."""
    fpr, tpr, thr = roc_curve(y_true, scores)
    idx = _thin(len(fpr), max_points)
    return {"fpr": [float(v) for v in fpr[idx]], "tpr": [float(v) for v in tpr[idx]],
            "thresholds": [None if not np.isfinite(t) else float(t) for t in thr[idx]],   # first is +inf
            "auc": float(roc_auc_score(y_true, scores))}


def pr_points(y_true, scores, max_points: int = config.ROC_MAX_POINTS) -> dict:
    precision, recall, _ = precision_recall_curve(y_true, scores)
    idx = _thin(len(precision), max_points)
    return {"precision": [float(v) for v in precision[idx]], "recall": [float(v) for v in recall[idx]],
            "average_precision": float(average_precision_score(y_true, scores))}


# ----------------------------------------------------------------------------- held-out evaluation
def run_evaluate(model_path: Path = config.MODEL_JOBLIB, clean_csv: Path = config.CLEAN_CSV,
                 splits_csv: Path = config.SPLITS_CSV, metrics_path: Path = config.METRICS_JSON,
                 predictions_csv: Path = config.TEST_PREDICTIONS_CSV) -> dict:
    log.info("=== Stage 5: evaluation on the held-out test set (fold %d) ===", config.PRIMARY_TEST_FOLD)
    bundle = joblib.load(model_path)
    _, test = load_train_test(clean_csv, splits_csv)
    check_no_test_rows(pd.DataFrame({config.ID_COL: bundle["fit_job_ids"]}), test)   # model never saw fold 3
    if (test.company_fold != config.PRIMARY_TEST_FOLD).any():
        raise ValueError("Evaluation rows must all come from the held-out fold.")

    scores = bundle["pipeline"].predict_proba(feature_inputs(test))[:, 1]
    y = test[config.TARGET].to_numpy()
    at_tuned = classification_metrics(y, scores, bundle["threshold"])
    at_default = classification_metrics(y, scores, 0.5)
    metrics = {
        "model_version": bundle["model_version"], "model_name": bundle["model_name"],
        "model_description": bundle["model_description"],
        "evaluated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "test_set": {"fold": config.PRIMARY_TEST_FOLD, "rows": int(len(test)), "fraud": int(y.sum()),
                     "genuine": int(len(y) - y.sum())},
        "train_set": {"rows_fitted": int(len(bundle["fit_job_ids"])),
                      "outliers_removed": bundle["outliers"]["rows_removed"]},
        "threshold": {"value": float(bundle["threshold"]),
                      "chosen_by": "max fraud-class F1 on out-of-fold predictions of training folds 0, 1, 2, 4"},
        "metrics": at_tuned,                                        # headline numbers (tuned threshold)
        "metrics_at_0_5": at_default,                               # for transparency
        "roc_curve": roc_points(y, scores),
        "pr_curve": pr_points(y, scores),
        "cv_summary": bundle["cv_summary"],
    }
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    pd.DataFrame({config.ID_COL: test[config.ID_COL], "fraudulent": y, "score": scores,
                  "predicted": (scores >= bundle["threshold"]).astype(int)}).to_csv(predictions_csv, index=False)

    m, cm = at_tuned, at_tuned["confusion_matrix"]
    log.info("Model %s (%s), threshold %.4f", bundle["model_name"], bundle["model_version"], bundle["threshold"])
    log.info("TEST (%d rows, %d fraud): accuracy %.4f | precision %.4f | recall %.4f | F1 %.4f | "
             "ROC-AUC %.4f | PR-AUC %.4f", m["n"], m["n_fraud"], m["accuracy"], m["precision"], m["recall"],
             m["f1"], m["roc_auc"], m["pr_auc"])
    log.info("Confusion matrix (rows actual, cols predicted): TN %d  FP %d | FN %d  TP %d",
             cm["tn"], cm["fp"], cm["fn"], cm["tp"])
    log.info("At threshold 0.5: precision %.4f | recall %.4f | F1 %.4f", at_default["precision"],
             at_default["recall"], at_default["f1"])
    log.info("Wrote %s and %s", metrics_path, predictions_csv)
    return metrics


if __name__ == "__main__":
    run_evaluate()
