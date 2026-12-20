"""Registration (C1), OAuth2 password-flow login returning a JWT (C2) and the current user (C3)."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.db import USERS, utcnow
from app.errors import AuthenticationError, ConflictError
from app.schemas import Token, UserCreate, UserOut
from app.security import authenticate, create_access_token, get_current_user, get_db, get_settings_dep, hash_password
from app.serializers import user_out
from app.settings import Settings

router = APIRouter(tags=["auth"])
log = logging.getLogger("app.auth")


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED,
             summary="Create a user account (role 'user')")
def register(body: UserCreate, db: Database = Depends(get_db)) -> UserOut:
    email, username_lower = body.email.lower(), body.username.lower()
    if db[USERS].find_one({"$or": [{"email": email}, {"username_lower": username_lower}]}):
        raise ConflictError("An account with this username or email already exists.")
    now = utcnow()
    doc = {"username": body.username, "username_lower": username_lower, "email": email,
           "password_hash": hash_password(body.password), "role": "user", "is_active": True,
           "created_at": now, "updated_at": now}
    try:
        doc["_id"] = db[USERS].insert_one(doc).inserted_id
    except DuplicateKeyError:                                     # race with a parallel registration
        raise ConflictError("An account with this username or email already exists.")
    log.info("Registered user '%s'", body.username)
    return user_out(doc)


@router.post("/token", response_model=Token, summary="OAuth2 password flow: username (or email) + password")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Database = Depends(get_db),
          settings: Settings = Depends(get_settings_dep)) -> Token:
    user = authenticate(db, form.username, form.password)
    if user is None:
        raise AuthenticationError("Incorrect username or password")       # generic on purpose (C6)
    token, expires_in = create_access_token(user, settings)
    return Token(access_token=token, expires_in=expires_in, role=user["role"], username=user["username"])


@router.get("/users/me", response_model=UserOut, summary="The logged-in user")
def me(user: dict = Depends(get_current_user)) -> UserOut:
    return user_out(user)
