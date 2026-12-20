"""Admin-only routes (C4): manage users, view all users' prediction logs, reload the model, view
pipeline logs. Every route requires the admin role (valid non-admin token -> 403).

The model is RELOADED from the saved Phase 3 artifact; the API does not retrain it (retraining
stays an offline pipeline step: python -m pipeline.model / pipeline.evaluate).
"""
from __future__ import annotations

import logging
import re
from collections import deque
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Path, Query, Request, Response, status
from pymongo.database import Database

from app.db import PREDICTIONS, USERS, sync_metrics, to_object_id, utcnow
from app.errors import ConflictError, NotFoundError, ResourceUnavailableError
from app.routers.predictions import list_predictions
from app.schemas import Label, ModelInfo, PredictionList, UserAdminUpdate, UserList, UserOut
from app.security import get_db, require_admin
from app.serializers import user_out

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])
log = logging.getLogger("app.admin")


# ----------------------------------------------------------------------------- users
def _user(db: Database, user_id: str) -> dict:
    doc = db[USERS].find_one({"_id": to_object_id(user_id)})
    if doc is None:
        raise NotFoundError("User not found.")
    return doc


@router.get("/users", response_model=UserList, summary="List users (query: role, is_active, search)")
def list_users(role: Optional[Literal["user", "admin"]] = None, is_active: Optional[bool] = None,
               search: Optional[str] = Query(None, max_length=100, description="Part of username or email"),
               skip: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100),
               db: Database = Depends(get_db)) -> UserList:
    query: dict = {}
    if role:
        query["role"] = role
    if is_active is not None:
        query["is_active"] = is_active
    if search:
        pattern = re.escape(search.strip().lower())
        query["$or"] = [{"username_lower": {"$regex": pattern}}, {"email": {"$regex": pattern}}]
    total = db[USERS].count_documents(query)
    docs = db[USERS].find(query).sort("created_at", 1).skip(skip).limit(limit)
    return UserList(items=[user_out(d) for d in docs], total=total, skip=skip, limit=limit)


@router.get("/users/{user_id}", response_model=UserOut)
def get_user(user_id: str = Path(...), db: Database = Depends(get_db)) -> UserOut:
    return user_out(_user(db, user_id))


@router.put("/users/{user_id}", response_model=UserOut, summary="Change a user's role and/or active status")
def update_user(body: UserAdminUpdate, user_id: str = Path(...), admin: dict = Depends(require_admin),
                db: Database = Depends(get_db)) -> UserOut:
    doc = _user(db, user_id)
    if doc["_id"] == admin["_id"] and (body.role == "user" or body.is_active is False):
        raise ConflictError("Administrators cannot demote or deactivate their own account.")
    changes = {k: v for k, v in body.model_dump().items() if v is not None}
    changes["updated_at"] = utcnow()
    db[USERS].update_one({"_id": doc["_id"]}, {"$set": changes})
    log.info("Admin '%s' updated user '%s': %s", admin["username"], doc["username"],
             {k: v for k, v in changes.items() if k != "updated_at"})
    return user_out({**doc, **changes})


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_user(user_id: str = Path(...), delete_predictions: bool = Query(False),
                admin: dict = Depends(require_admin), db: Database = Depends(get_db)) -> Response:
    doc = _user(db, user_id)
    if doc["_id"] == admin["_id"]:
        raise ConflictError("Administrators cannot delete their own account.")
    db[USERS].delete_one({"_id": doc["_id"]})
    if delete_predictions:
        db[PREDICTIONS].delete_many({"user_id": doc["_id"]})
    log.info("Admin '%s' deleted user '%s' (predictions deleted: %s)", admin["username"], doc["username"],
             delete_predictions)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ----------------------------------------------------------------------------- all users' logs
@router.get("/predictions", response_model=PredictionList, summary="All users' prediction logs")
def all_predictions(user_id: Optional[str] = Query(None), username: Optional[str] = Query(None, max_length=30),
                    label: Optional[Label] = None, has_feedback: Optional[bool] = None,
                    sort: Literal["newest", "oldest"] = "newest", skip: int = Query(0, ge=0),
                    limit: int = Query(20, ge=1, le=100), db: Database = Depends(get_db)) -> PredictionList:
    base: dict = {}
    if user_id:
        base["user_id"] = to_object_id(user_id)
    if username:
        base["username"] = username
    return list_predictions(db, base, skip, limit, label, has_feedback, sort)


@router.get("/logs", summary="Last lines of the pipeline log (backend/logs/pipeline.log)")
def pipeline_logs(request: Request, lines: int = Query(200, ge=1, le=2000)) -> dict:
    path = request.app.state.settings.pipeline_log_path
    if not path.exists():
        raise NotFoundError("No pipeline log found.")
    with path.open(encoding="utf-8", errors="replace") as fh:
        tail = [line.rstrip("\n") for line in deque(fh, maxlen=lines)]
    return {"file": path.name, "lines": tail, "count": len(tail)}


# ----------------------------------------------------------------------------- model
@router.get("/model", response_model=ModelInfo, summary="The loaded model")
def model_info(request: Request) -> ModelInfo:
    return ModelInfo(**request.app.state.model_service.info())


@router.post("/model/reload", response_model=ModelInfo, summary="Reload the model and metrics from the saved artifacts")
def reload_model(request: Request, admin: dict = Depends(require_admin), db: Database = Depends(get_db)) -> ModelInfo:
    service = request.app.state.model_service
    try:
        service.load()
    except Exception:
        raise ResourceUnavailableError("The model could not be reloaded; the previous model stays active.")
    sync_metrics(db, request.app.state.settings.metrics_path)
    log.info("Admin '%s' reloaded the model: %s", admin["username"], service.info()["model_version"])
    return ModelInfo(**service.info())
