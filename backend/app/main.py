"""FastAPI application factory.

Lifespan (runs once at startup, requirement B4):
  1. connect to MongoDB Atlas (unless a database is injected, e.g. the in-memory test database);
  2. create the indexes (unique email / username, history lookups, one metrics doc per version);
  3. load the model bundle ONCE into app.state.model_service (never per request);
  4. store the held-out metrics (artifacts/metrics.json) in MongoDB with version + timestamp;
  5. create the first admin from ADMIN_* settings if no admin exists yet.

Run from the backend/ folder:   uvicorn app.main:create_app --factory --reload
Interactive docs: http://127.0.0.1:8000/docs
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from pymongo.database import Database

from app import db as dbm
from app.errors import register_exception_handlers
from app.model_service import ModelService
from app.routers import admin, auth, metrics, pipeline, predictions
from app.settings import Settings, get_settings

log = logging.getLogger("app")


def _configure_logging() -> None:
    if not logging.getLogger("app").handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s | %(name)s | %(levelname)s | %(message)s"))
        logging.getLogger("app").addHandler(handler)
        logging.getLogger("app").setLevel(logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings: Settings = app.state.settings
    client = None
    if app.state.db is None:
        client, app.state.db = dbm.connect(settings.mongodb_uri.get_secret_value(), settings.mongodb_db)
        log.info("Connected to MongoDB database '%s'", settings.mongodb_db)
    db: Database = app.state.db
    dbm.ensure_indexes(db)
    try:
        app.state.model_service.load()
    except Exception:
        log.error("Starting WITHOUT a model: /predict will return 503 until an admin reloads it.")
    dbm.sync_metrics(db, settings.metrics_path)
    dbm.seed_admin(db, settings.admin_username, settings.admin_email,
                   settings.admin_password.get_secret_value() if settings.admin_password else None)
    yield
    if client is not None:
        client.close()


def create_app(settings: Settings | None = None, db: Database | None = None,
               model_service: ModelService | None = None) -> FastAPI:
    _configure_logging()
    settings = settings or get_settings()
    app = FastAPI(title="Fake Job Posting Detection API", version="1.0.0", lifespan=lifespan,
                  description="Classifies job postings as genuine or fraudulent. Login via POST /token "
                              "(OAuth2 password flow) and send the JWT as a Bearer token.")
    app.state.settings = settings
    app.state.db = db
    app.state.model_service = model_service or ModelService(settings.model_path)

    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=True,
                       allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
                       allow_headers=["Authorization", "Content-Type"])
    register_exception_handlers(app)
    for r in (auth.router, predictions.router, metrics.router, pipeline.router, admin.router):
        app.include_router(r)

    @app.get("/health", tags=["health"], summary="Liveness check (public, no data)")
    def health(request: Request) -> dict:
        db_ok = True
        try:
            request.app.state.db.command("ping")
        except Exception:
            db_ok = False
        return {"status": "ok" if db_ok and request.app.state.model_service.ready else "degraded",
                "database": "ok" if db_ok else "unavailable",
                "model_loaded": request.app.state.model_service.ready}

    return app
