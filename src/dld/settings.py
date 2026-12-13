"""Runtime settings read from the environment."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache


def _bool_env(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _int_env(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    value = int(raw)
    if value < 1:
        raise ValueError(f"{name} must be at least 1")
    return value


@dataclass(frozen=True)
class Settings:
    database_url: str
    session_secure: bool
    session_idle_minutes: int
    lockout_threshold: int
    lockout_minutes: int
    session_cookie_name: str
    csrf_cookie_name: str


@lru_cache
def get_settings() -> Settings:
    return Settings(
        database_url=os.environ.get("DLD_DATABASE_URL", "sqlite:///./dld.db"),
        session_secure=_bool_env("DLD_SESSION_SECURE", False),
        session_idle_minutes=_int_env("DLD_SESSION_IDLE_MINUTES", 30),
        lockout_threshold=_int_env("DLD_LOCKOUT_THRESHOLD", 5),
        lockout_minutes=_int_env("DLD_LOCKOUT_MINUTES", 15),
        session_cookie_name=os.environ.get("DLD_SESSION_COOKIE", "dld_session"),
        csrf_cookie_name=os.environ.get("DLD_CSRF_COOKIE", "dld_csrf"),
    )
