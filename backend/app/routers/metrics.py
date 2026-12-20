"""Model metrics from MongoDB (B5): the held-out evaluation of each model version.

GET /metrics                    metrics of the active model (or ?model_version=...)
GET /metrics/history            all stored versions with their headline numbers
Both require a valid token (C3). The documents contain everything the dashboard charts need:
confusion matrix, ROC curve points, and accuracy / precision / recall / F1.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from pymongo import DESCENDING
from pymongo.database import Database

from app.db import METRICS, as_utc
from app.errors import NotFoundError
from app.security import get_current_user, get_db

router = APIRouter(prefix="/metrics", tags=["metrics"], dependencies=[Depends(get_current_user)])


def _clean(doc: dict) -> dict:
    doc = {k: v for k, v in doc.items() if k != "_id"}
    for k in ("evaluated_at", "stored_at"):
        if k in doc:
            doc[k] = as_utc(doc[k])
    return doc


@router.get("", summary="Held-out metrics of the active model (or a given version)")
def get_metrics(request: Request, model_version: Optional[str] = Query(None, max_length=100),
                db: Database = Depends(get_db)) -> dict:
    if model_version is None:
        model_version = request.app.state.model_service.info().get("model_version")
    doc = db[METRICS].find_one({"model_version": model_version}) if model_version else None
    if doc is None and request.query_params.get("model_version") is None:
        doc = db[METRICS].find_one(sort=[("evaluated_at", DESCENDING)])          # fallback: latest stored
    if doc is None:
        raise NotFoundError("No metrics stored for this model version.")
    return _clean(doc)


@router.get("/history", summary="Headline metrics of every stored model version")
def metrics_history(db: Database = Depends(get_db)) -> list[dict]:
    out = []
    for d in db[METRICS].find({}, {"model_version": 1, "model_name": 1, "evaluated_at": 1, "metrics": 1}) \
                          .sort("evaluated_at", DESCENDING):
        m = d.get("metrics", {})
        out.append({"model_version": d["model_version"], "model_name": d.get("model_name"),
                    "evaluated_at": as_utc(d.get("evaluated_at")),
                    **{k: m.get(k) for k in ("accuracy", "precision", "recall", "f1", "roc_auc")}})
    return out
