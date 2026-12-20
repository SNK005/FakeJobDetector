"""Application settings. Secrets come ONLY from environment variables or backend/.env (git-ignored).

Required: MONGODB_URI and JWT_SECRET (at least 32 characters). See backend/.env.example.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal, Optional

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from pipeline import config as pipeline_config

ENV_FILE = pipeline_config.BACKEND_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    # --- MongoDB Atlas
    mongodb_uri: SecretStr
    mongodb_db: str = "fake_job_detection"

    # --- JWT (requirement C2: signed, short-lived, secret from the environment)
    jwt_secret: SecretStr
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    access_token_expire_minutes: int = Field(default=30, ge=15, le=30)

    # --- CORS (requirement C6: only the frontend origin). Comma-separated list, no wildcard.
    cors_origins: str = "http://localhost:3000"

    # --- model artifacts produced by Phase 3 (read-only for the API)
    model_path: Path = pipeline_config.MODEL_JOBLIB
    metrics_path: Path = pipeline_config.METRICS_JSON
    pipeline_log_path: Path = pipeline_config.LOG_DIR / "pipeline.log"

    # --- optional first admin, created at startup only if no admin exists yet
    admin_username: Optional[str] = None
    admin_email: Optional[str] = None
    admin_password: Optional[SecretStr] = None

    @field_validator("jwt_secret")
    @classmethod
    def secret_is_strong(cls, v: SecretStr) -> SecretStr:
        if len(v.get_secret_value()) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters long")
        return v

    @field_validator("cors_origins")
    @classmethod
    def no_wildcard_origin(cls, v: str) -> str:
        origins = [o.strip() for o in v.split(",") if o.strip()]
        if not origins or any(o == "*" for o in origins):
            raise ValueError("CORS_ORIGINS must list explicit frontend origins (no '*')")
        return ",".join(origins)

    @property
    def cors_origin_list(self) -> list[str]:
        return self.cors_origins.split(",")


@lru_cache
def get_settings() -> Settings:
    return Settings()
