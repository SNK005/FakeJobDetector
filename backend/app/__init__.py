"""FastAPI backend for Fake Job Posting Detection (Phase 4).

Modules:
    settings.py       configuration and secrets, loaded from environment variables / backend/.env
    db.py             MongoDB connection, collections, indexes, metrics sync, admin seeding
    security.py       Argon2 password hashing, JWT creation/verification, auth dependencies, RBAC
    errors.py         custom exceptions and exception handlers (consistent JSON error bodies)
    schemas.py        Pydantic request/response models
    model_service.py  loads the saved model bundle once (lifespan) and runs clean -> features -> model
    routers/          auth, predict, predictions (CRUD), metrics, pipeline stages, admin
    main.py           application factory with lifespan and restricted CORS

Run from the backend/ folder:   uvicorn app.main:create_app --factory --reload
"""
