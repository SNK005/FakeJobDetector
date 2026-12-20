"""Predictions: POST /predict (B4) and full CRUD on the `predictions` collection (B6).

Create  POST /predict  or  POST /predictions   run the model and store the result
Read    GET  /predictions                      own history (query: skip, limit, label, has_feedback, sort)
        GET  /predictions/{prediction_id}      one prediction (path parameter)
Update  PUT  /predictions/{prediction_id}      replace the user's feedback + notes
Delete  DELETE /predictions/{prediction_id}    remove it from the history

Users only ever see their own predictions (other ids -> 404); admins can see everything here and
through /admin/predictions.
"""
from __future__ import annotations

import logging
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Path, Query, Request, Response, status
from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from app.analysis import build_analysis
from app.db import PREDICTIONS, to_object_id, utcnow
from app.errors import NotFoundError
from app.model_service import ModelService
from app.schemas import JobPostingInput, Label, PredictionList, PredictionOut, PredictionUpdate
from app.security import get_current_user, get_db
from app.serializers import prediction_out

router = APIRouter(tags=["predictions"])
log = logging.getLogger("app.predictions")


def get_model_service(request: Request) -> ModelService:
    return request.app.state.model_service


def _create(body: JobPostingInput, user: dict, db: Database, model: ModelService) -> PredictionOut:
    posting = body.model_dump()
    result = model.predict(posting)                       # unchanged: label, probability, threshold
    try:
        analysis = build_analysis(model, posting, result)     # separate; never modifies `result`
    except Exception:
        log.exception("Analysis failed; saving the prediction without it")
        analysis = None
    now = utcnow()
    doc = {"user_id": user["_id"], "username": user["username"], "input": posting, "result": result,
           "analysis": analysis, "feedback": None, "notes": None, "created_at": now, "updated_at": now}
    doc["_id"] = db[PREDICTIONS].insert_one(doc).inserted_id          # every prediction is saved (B4)
    log.info("Prediction %s by '%s': %s (p=%.4f)", doc["_id"], user["username"], result["label"],
             result["fraud_probability"])
    return prediction_out(doc)


@router.post("/predict", response_model=PredictionOut, summary="Classify a job posting (saved to your history)")
def predict(body: JobPostingInput, user: dict = Depends(get_current_user), db: Database = Depends(get_db),
            model: ModelService = Depends(get_model_service)) -> PredictionOut:
    return _create(body, user, db, model)


@router.post("/predictions", response_model=PredictionOut, status_code=status.HTTP_201_CREATED,
             summary="Create a prediction (same as POST /predict, REST style)")
def create_prediction(body: JobPostingInput, user: dict = Depends(get_current_user),
                      db: Database = Depends(get_db), model: ModelService = Depends(get_model_service)) -> PredictionOut:
    return _create(body, user, db, model)


def _owned(db: Database, prediction_id: str, user: dict) -> dict:
    query = {"_id": to_object_id(prediction_id)}
    if user["role"] != "admin":
        query["user_id"] = user["_id"]
    doc = db[PREDICTIONS].find_one(query)
    if doc is None:
        raise NotFoundError("Prediction not found.")
    return doc


def list_predictions(db: Database, base: dict, skip: int, limit: int, label: Optional[str],
                     has_feedback: Optional[bool], sort: str) -> PredictionList:
    query = dict(base)
    if label:
        query["result.label"] = label
    if has_feedback is not None:
        query["feedback"] = {"$ne": None} if has_feedback else None
    total = db[PREDICTIONS].count_documents(query)
    cursor = (db[PREDICTIONS].find(query).sort([("created_at", DESCENDING if sort == "newest" else ASCENDING),
                                                ("_id", DESCENDING if sort == "newest" else ASCENDING)])
              .skip(skip).limit(limit))
    return PredictionList(items=[prediction_out(d) for d in cursor], total=total, skip=skip, limit=limit)


@router.get("/predictions", response_model=PredictionList, summary="Your prediction history")
def my_predictions(skip: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100),
                   label: Optional[Label] = Query(None, description="Filter by predicted label"),
                   has_feedback: Optional[bool] = Query(None), sort: Literal["newest", "oldest"] = "newest",
                   user: dict = Depends(get_current_user), db: Database = Depends(get_db)) -> PredictionList:
    return list_predictions(db, {"user_id": user["_id"]}, skip, limit, label, has_feedback, sort)


@router.get("/predictions/{prediction_id}", response_model=PredictionOut)
def get_prediction(prediction_id: str = Path(..., description="Prediction id"),
                   user: dict = Depends(get_current_user), db: Database = Depends(get_db)) -> PredictionOut:
    return prediction_out(_owned(db, prediction_id, user))


@router.put("/predictions/{prediction_id}", response_model=PredictionOut,
            summary="Replace your feedback and notes on a prediction")
def update_prediction(body: PredictionUpdate, prediction_id: str = Path(...),
                      user: dict = Depends(get_current_user), db: Database = Depends(get_db)) -> PredictionOut:
    doc = _owned(db, prediction_id, user)
    changes = {"feedback": body.feedback, "notes": body.notes, "updated_at": utcnow()}
    db[PREDICTIONS].update_one({"_id": doc["_id"]}, {"$set": changes})
    return prediction_out({**doc, **changes})


@router.delete("/predictions/{prediction_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_prediction(prediction_id: str = Path(...), user: dict = Depends(get_current_user),
                      db: Database = Depends(get_db)) -> Response:
    doc = _owned(db, prediction_id, user)
    db[PREDICTIONS].delete_one({"_id": doc["_id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
