"""Convert MongoDB documents into response models (ObjectId -> str, naive datetimes -> UTC)."""
from __future__ import annotations

from app.db import as_utc
from app.schemas import PredictionOut, UserOut


def user_out(doc: dict) -> UserOut:
    return UserOut(id=str(doc["_id"]), username=doc["username"], email=doc["email"], role=doc["role"],
                   is_active=doc.get("is_active", True), created_at=as_utc(doc["created_at"]),
                   updated_at=as_utc(doc.get("updated_at")))


def prediction_out(doc: dict) -> PredictionOut:
    return PredictionOut(id=str(doc["_id"]), user_id=str(doc["user_id"]), username=doc["username"],
                         input=doc["input"], result=doc["result"], analysis=doc.get("analysis"),
                         feedback=doc.get("feedback"),
                         notes=doc.get("notes"), created_at=as_utc(doc["created_at"]),
                         updated_at=as_utc(doc.get("updated_at")))
