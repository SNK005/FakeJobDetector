"""The five pipeline stages exposed through FastAPI (Section 3: "exposed through FastAPI endpoints").

GET  /pipeline/stages            status + key results of every stage, read from its saved outputs
POST /pipeline/gather/validate   Stage 1: validate one raw record with the gather.py Pydantic model
POST /pipeline/clean             Stage 2: clean one posting with clean.py (exact training rules)
POST /pipeline/features          Stage 3: active features of one posting (fitted preprocessor)
Stage 4 (model) = POST /predict, Stage 5 (evaluation) = GET /metrics.

All routes need a valid token. Nothing here rewrites data, refits transformers or retrains the
model: the API never changes the approved dataset, split or artifacts.
"""
from __future__ import annotations

import json
from typing import Any

import pandas as pd
from fastapi import APIRouter, Body, Depends
from pydantic import ValidationError

from pipeline import config
from pipeline.gather import RawJobPosting

from app.model_service import ModelService, model_dump_row
from app.routers.predictions import get_model_service
from app.schemas import JobPostingInput
from app.security import get_current_user

router = APIRouter(prefix="/pipeline", tags=["pipeline"], dependencies=[Depends(get_current_user)])


def _json(path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def stage_summaries() -> list[dict]:
    manifest = _json(config.MANIFEST_JSON)
    features = _json(config.FEATURES_REPORT_JSON)
    cv = _json(config.CV_RESULTS_JSON)
    metrics = _json(config.METRICS_JSON)
    removed = len(pd.read_csv(config.REMOVED_DUPLICATES_CSV)) if config.REMOVED_DUPLICATES_CSV.exists() else None
    splits = pd.read_csv(config.SPLITS_CSV, usecols=["split_primary", "company_fold"]) if config.SPLITS_CSV.exists() else None

    def status(x):
        return "completed" if x is not None else "outputs not found"

    return [
        {"stage": 1, "name": "Data gathering", "module": "pipeline/gather.py", "status": status(manifest),
         "endpoint": "POST /pipeline/gather/validate",
         "summary": None if manifest is None else {
             "dataset": manifest["dataset"], "source_url": manifest["source_url"], "rows": manifest["rows"],
             "columns": manifest["columns"], "class_counts": manifest["class_counts"],
             "missing_cells": manifest["missing_cells"], "sha256": manifest["sha256"]}},
        {"stage": 2, "name": "Data cleaning", "module": "pipeline/clean.py",
         "status": status(removed), "endpoint": "POST /pipeline/clean",
         "summary": None if removed is None or manifest is None else {
             "rows_before": manifest["rows"], "exact_duplicates_removed": removed,
             "rows_after": manifest["rows"] - removed,
             "missing_values": "flags + 'Unknown' categories + empty text; salary numbers imputed in stage 3",
             "text": "HTML unescape, Unicode NFKC, placeholder tokens, glued words split, lowercase, whitespace"}},
        {"stage": 3, "name": "Feature engineering", "module": "pipeline/features.py (+ split.py)",
         "status": status(features), "endpoint": "POST /pipeline/features",
         "summary": None if features is None else {
             "split": None if splits is None else {"train_rows": int((splits.split_primary == "train").sum()),
                                                   "test_rows": int((splits.split_primary == "test").sum()),
                                                   "test_fold": config.PRIMARY_TEST_FOLD},
             "outliers": {k: features["outliers"][k] for k in ("method", "k", "rows_removed", "genuine_removed",
                                                                "fraud_removed")},
             "n_features": features["features"]["n_features"], "blocks": features["features"]["blocks"],
             "transformations": features["transformations_fitted_on_training_only"]}},
        {"stage": 4, "name": "Model", "module": "pipeline/model.py", "status": status(cv),
         "endpoint": "POST /predict",
         "summary": None if cv is None else {
             "selected_model": cv["selected_model"], "selection_rule": cv["selection_rule"],
             "cv_folds": cv["cv_folds"], "held_out_fold_untouched": cv["held_out_fold_untouched"],
             "candidates": {n: {"oof_f1": m["oof"]["f1"], "oof_precision": m["oof"]["precision"],
                                "oof_recall": m["oof"]["recall"], "oof_pr_auc": m["oof"]["pr_auc"]}
                            for n, m in cv["models"].items()}}},
        {"stage": 5, "name": "Evaluation", "module": "pipeline/evaluate.py", "status": status(metrics),
         "endpoint": "GET /metrics",
         "summary": None if metrics is None else {
             "model_version": metrics["model_version"], "test_rows": metrics["test_set"]["rows"],
             **{k: metrics["metrics"][k] for k in ("accuracy", "precision", "recall", "f1", "roc_auc")}}},
    ]


@router.get("/stages", summary="Status and key results of the five pipeline stages")
def stages() -> list[dict]:
    return stage_summaries()


@router.post("/gather/validate", summary="Stage 1: validate a raw record against the gather schema")
def gather_validate(record: dict[str, Any] = Body(..., examples=[{
        "job_id": 1, "title": "Engineer", "telecommuting": 0, "has_company_logo": 1, "has_questions": 0,
        "fraudulent": 0}])) -> dict:
    try:
        valid = RawJobPosting.model_validate(record)
    except ValidationError as err:
        return {"valid": False, "errors": [{"field": ".".join(map(str, e["loc"])), "message": e["msg"]}
                                           for e in err.errors()]}
    return {"valid": True, "record": valid.model_dump(), "errors": []}


@router.post("/clean", summary="Stage 2: the cleaned form of one posting")
def clean(body: JobPostingInput) -> dict:
    cleaned = ModelService.clean_posting(body.model_dump())
    row = model_dump_row(cleaned)
    row.pop(config.ID_COL, None)
    row.pop(config.TARGET, None)                              # placeholders, not real data
    return {"cleaned": row}


@router.post("/features", summary="Stage 3: active features of one posting")
def features(body: JobPostingInput, model: ModelService = Depends(get_model_service)) -> dict:
    return model.features(body.model_dump())
