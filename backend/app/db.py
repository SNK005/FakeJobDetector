"""MongoDB access: connection, collections, indexes, metrics sync and first-admin seeding.

Collections (requirement 5.2: users, prediction logs and model metrics saved in MongoDB):
    users        accounts: username, email, Argon2 password hash, role, is_active, timestamps
    predictions  one document per prediction: user, input, output, model version, timestamps,
                 plus the user's optional feedback/notes (full CRUD collection, requirement B6)
    metrics      held-out evaluation results per model version with timestamps (requirement B5)
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database

from app.errors import InvalidIdError

log = logging.getLogger("app.db")

USERS, PREDICTIONS, METRICS = "users", "predictions", "metrics"


def connect(uri: str, db_name: str) -> tuple[MongoClient, Database]:
    """Connect to MongoDB (Atlas) and verify the connection with a ping."""
    client = MongoClient(uri, serverSelectionTimeoutMS=8000, tz_aware=True, appname="fake-job-detection-api")
    client.admin.command("ping")
    return client, client[db_name]


def ensure_indexes(db: Database) -> None:
    db[USERS].create_index([("email", ASCENDING)], unique=True, name="uniq_email")
    db[USERS].create_index([("username_lower", ASCENDING)], unique=True, name="uniq_username")
    db[PREDICTIONS].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)], name="user_history")
    db[PREDICTIONS].create_index([("created_at", DESCENDING)], name="recent")
    db[METRICS].create_index([("model_version", ASCENDING)], unique=True, name="uniq_model_version")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(value: datetime | None) -> datetime | None:
    """MongoDB may return naive datetimes (always UTC); make them timezone-aware."""
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def to_object_id(value: str) -> ObjectId:
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        raise InvalidIdError(f"'{value}' is not a valid id.")


def sync_metrics(db: Database, metrics_path: Path) -> dict | None:
    """Store the evaluation results (artifacts/metrics.json) in MongoDB with model version and
    timestamp. Idempotent: one document per model version."""
    if not metrics_path.exists():
        log.warning("Metrics file %s not found; GET /metrics will return 404 until it exists.", metrics_path)
        return None
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    doc = {**metrics, "evaluated_at": datetime.fromisoformat(metrics["evaluated_at"]), "stored_at": utcnow()}
    db[METRICS].update_one({"model_version": metrics["model_version"]},
                           {"$setOnInsert": doc}, upsert=True)
    return db[METRICS].find_one({"model_version": metrics["model_version"]})


def seed_admin(db: Database, username: str | None, email: str | None, password: str | None) -> bool:
    """Create the first admin from settings if none exists. Returns True if one was created."""
    from app.security import hash_password                    # local import avoids a cycle

    if not (username and email and password) or db[USERS].count_documents({"role": "admin"}) > 0:
        return False
    now = utcnow()
    db[USERS].insert_one({"username": username, "username_lower": username.lower(), "email": email.lower(),
                          "password_hash": hash_password(password), "role": "admin", "is_active": True,
                          "created_at": now, "updated_at": now})
    log.info("Created the first admin account '%s' from settings.", username)
    return True
