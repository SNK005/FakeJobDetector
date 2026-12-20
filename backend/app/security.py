"""Password hashing, JWT tokens, authentication dependencies and role-based access control.

- Passwords: Argon2id via pwdlib (salted, memory-hard). Plain-text passwords are never stored,
  logged or returned (requirement C1).
- Tokens: OAuth2 password flow (POST /token) returns a signed JWT that expires after
  ACCESS_TOKEN_EXPIRE_MINUTES (15-30) and contains the user id ("sub"), role and expiry (C2).
- get_current_user decodes and verifies the token and loads the user; missing, invalid or expired
  tokens -> 401 (C3). require_admin -> 403 for valid users without the admin role (C4).
"""
from __future__ import annotations

from datetime import timedelta

import jwt
from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher
from pymongo.database import Database

from app.db import USERS, to_object_id, utcnow
from app.errors import AuthenticationError, InvalidIdError, PermissionDeniedError
from app.settings import Settings

password_hasher = PasswordHash((Argon2Hasher(),))
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token", auto_error=False)


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password, password_hash)
    except Exception:                                             # malformed hash -> treat as wrong
        return False


# a real Argon2 hash used to spend the same time when the user does not exist (no user enumeration)
DUMMY_HASH = hash_password("not-a-real-password-used-for-timing")


# ----------------------------------------------------------------------------- shared dependencies
def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Database:
    return request.app.state.db


# ----------------------------------------------------------------------------- tokens
def create_access_token(user: dict, settings: Settings) -> tuple[str, int]:
    expires_in = settings.access_token_expire_minutes * 60
    now = utcnow()
    payload = {"sub": str(user["_id"]), "username": user["username"], "role": user["role"],
               "iat": now, "exp": now + timedelta(seconds=expires_in)}
    token = jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm=settings.jwt_algorithm)
    return token, expires_in


def decode_token(token: str, settings: Settings) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret.get_secret_value(), algorithms=[settings.jwt_algorithm],
                          options={"require": ["exp", "sub", "role"]})
    except jwt.ExpiredSignatureError:
        raise AuthenticationError("Token has expired")
    except jwt.InvalidTokenError:
        raise AuthenticationError("Could not validate credentials")


def authenticate(db: Database, username_or_email: str, password: str) -> dict | None:
    """Return the user for valid credentials, else None. Same work either way (generic failure)."""
    key = username_or_email.strip().lower()
    user = db[USERS].find_one({"email": key} if "@" in key else {"username_lower": key})
    if user is None:
        verify_password(password, DUMMY_HASH)
        return None
    if not verify_password(password, user["password_hash"]) or not user.get("is_active", True):
        return None
    return user


# ----------------------------------------------------------------------------- auth dependencies
def get_current_user(token: str | None = Depends(oauth2_scheme), db: Database = Depends(get_db),
                     settings: Settings = Depends(get_settings_dep)) -> dict:
    if not token:
        raise AuthenticationError("Not authenticated")
    payload = decode_token(token, settings)
    try:
        user = db[USERS].find_one({"_id": to_object_id(payload["sub"])})
    except InvalidIdError:
        raise AuthenticationError("Could not validate credentials")
    if user is None or not user.get("is_active", True):
        raise AuthenticationError("Could not validate credentials")
    return user                                                   # role comes from the database (authoritative)


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user.get("role") != "admin":
        raise PermissionDeniedError("Administrator role required.")
    return user
