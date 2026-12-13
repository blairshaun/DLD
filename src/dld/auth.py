"""Password sign-in, server-side sessions, and authorization helpers."""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import timedelta

from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from dld.audit import write_audit
from dld.constants import (
    AUTH_LOCKOUT,
    AUTH_LOGIN,
    AUTH_LOGIN_FAILED,
    AUTH_LOGOUT,
    INVALID_LOGIN_MESSAGE,
    LOCKED_MESSAGE,
)
from dld.db import as_utc, get_db, utcnow
from dld.models import User, UserSession, UserSite
from dld.passwords import burn_password_check, hash_password, needs_rehash, verify_password
from dld.settings import Settings, get_settings


class LoginRequired(Exception):
    """A browser page was opened without a live session."""


@dataclass
class LoginResult:
    ok: bool
    message: str
    user: User | None = None
    token: str | None = None


def hash_session_token(raw_token: str) -> str:
    """Hash the cookie secret. The raw secret is never stored."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def ensure_role(user: User, *roles: str) -> None:
    if user.role not in roles:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission for this action.",
        )


def require_roles(*roles: str):
    """FastAPI dependency: the signed-in user must have one of these roles."""
    if not roles:
        raise ValueError("require_roles needs at least one role")

    def dependency(user: User = Depends(get_current_user)) -> User:
        ensure_role(user, *roles)
        return user

    return dependency


def require_site_assignment(db: Session, user: User, site_id: int) -> UserSite:
    """Allow the request only when the user has a current assignment to the site."""
    assignment = db.scalar(
        select(UserSite).where(
            UserSite.user_id == user.id,
            UserSite.site_id == site_id,
            UserSite.revoked_at.is_(None),
        )
    )
    if assignment is None:
        raise HTTPException(status_code=403, detail="You do not have access to this site.")
    return assignment


def _session_is_current(row: UserSession, *, now, idle_minutes: int) -> bool:
    if row.revoked_at is not None:
        return False
    idle = now - as_utc(row.last_activity_at)
    return idle <= timedelta(minutes=idle_minutes)


def find_valid_session(
    db: Session,
    raw_token: str | None,
    *,
    refresh: bool,
) -> tuple[UserSession, User] | None:
    if not raw_token:
        return None
    settings = get_settings()
    row = db.scalar(
        select(UserSession).where(UserSession.token_hash == hash_session_token(raw_token))
    )
    if row is None:
        return None
    now = utcnow()
    if not _session_is_current(row, now=now, idle_minutes=settings.session_idle_minutes):
        return None
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        return None
    if refresh:
        row.last_activity_at = now
        db.commit()
    return row, user


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    """Require a live session. API-style callers receive 401."""
    settings = get_settings()
    found = find_valid_session(
        db,
        request.cookies.get(settings.session_cookie_name),
        refresh=True,
    )
    if found is None:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return found[1]


def require_page_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    """Require a live session. Browser pages redirect to /login."""
    settings = get_settings()
    found = find_valid_session(
        db,
        request.cookies.get(settings.session_cookie_name),
        refresh=True,
    )
    if found is None:
        raise LoginRequired()
    return found[1]


def csrf_token_for(request: Request) -> tuple[str, bool]:
    """Return the CSRF token and whether the response must set the cookie."""
    settings = get_settings()
    existing = request.cookies.get(settings.csrf_cookie_name)
    if existing:
        return existing, False
    return secrets.token_urlsafe(32), True


def csrf_matches(request: Request, submitted: str) -> bool:
    settings = get_settings()
    expected = request.cookies.get(settings.csrf_cookie_name, "")
    if not expected or not submitted:
        return False
    return secrets.compare_digest(expected, submitted)


def apply_csrf_cookie(response: Response, token: str, settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    response.set_cookie(
        settings.csrf_cookie_name,
        token,
        httponly=True,
        secure=settings.session_secure,
        samesite="lax",
        path="/",
    )


def apply_session_cookie(response: Response, raw_token: str, settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    response.set_cookie(
        settings.session_cookie_name,
        raw_token,
        httponly=True,
        secure=settings.session_secure,
        samesite="lax",
        path="/",
    )


def clear_auth_cookies(response: Response, settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    response.delete_cookie(
        settings.session_cookie_name,
        path="/",
        secure=settings.session_secure,
        httponly=True,
        samesite="lax",
    )


def attempt_login(db: Session, username: str, password: str) -> LoginResult:
    settings = get_settings()
    now = utcnow()
    name = username.strip()
    if len(name) > 128 or len(password) > 256:
        burn_password_check(password[:256])
        return LoginResult(False, INVALID_LOGIN_MESSAGE)

    user = db.scalar(select(User).where(User.username == name))
    if user is None:
        burn_password_check(password)
        write_audit(
            db,
            action=AUTH_LOGIN_FAILED,
            entity_type="user",
            entity_id="unknown",
            details={"username": name, "reason": "unknown_user"},
        )
        db.commit()
        return LoginResult(False, INVALID_LOGIN_MESSAGE)

    if user.locked_until is not None and as_utc(user.locked_until) > now:
        write_audit(
            db,
            action=AUTH_LOGIN_FAILED,
            entity_type="user",
            entity_id=str(user.id),
            actor_user_id=user.id,
            details={"username": user.username, "reason": "locked"},
        )
        db.commit()
        return LoginResult(False, LOCKED_MESSAGE)

    if user.locked_until is not None and as_utc(user.locked_until) <= now:
        user.locked_until = None
        user.failed_login_count = 0

    password_ok = verify_password(user.password_hash, password)
    if not password_ok:
        user.failed_login_count += 1
        user.updated_at = now
        write_audit(
            db,
            action=AUTH_LOGIN_FAILED,
            entity_type="user",
            entity_id=str(user.id),
            actor_user_id=user.id,
            details={
                "username": user.username,
                "reason": "bad_password",
                "failed_login_count": user.failed_login_count,
            },
        )
        if user.failed_login_count >= settings.lockout_threshold:
            user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
            write_audit(
                db,
                action=AUTH_LOCKOUT,
                entity_type="user",
                entity_id=str(user.id),
                actor_user_id=user.id,
                details={
                    "username": user.username,
                    "failed_login_count": user.failed_login_count,
                    "locked_until": user.locked_until.isoformat(),
                    "lockout_minutes": settings.lockout_minutes,
                },
            )
        db.commit()
        return LoginResult(False, INVALID_LOGIN_MESSAGE)

    if not user.is_active:
        write_audit(
            db,
            action=AUTH_LOGIN_FAILED,
            entity_type="user",
            entity_id=str(user.id),
            actor_user_id=user.id,
            details={"username": user.username, "reason": "inactive"},
        )
        db.commit()
        return LoginResult(False, INVALID_LOGIN_MESSAGE)

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    user.failed_login_count = 0
    user.locked_until = None
    user.updated_at = now
    raw_token = secrets.token_urlsafe(32)
    session = UserSession(
        user_id=user.id,
        token_hash=hash_session_token(raw_token),
        created_at=now,
        last_activity_at=now,
    )
    db.add(session)
    db.flush()
    write_audit(
        db,
        action=AUTH_LOGIN,
        entity_type="session",
        entity_id=str(session.id),
        actor_user_id=user.id,
        details={"username": user.username},
    )
    db.commit()
    return LoginResult(True, "", user, raw_token)


def revoke_current_session(db: Session, raw_token: str | None) -> None:
    if not raw_token:
        return
    row = db.scalar(
        select(UserSession).where(UserSession.token_hash == hash_session_token(raw_token))
    )
    if row is None or row.revoked_at is not None:
        return
    row.revoked_at = utcnow()
    user = db.get(User, row.user_id)
    write_audit(
        db,
        action=AUTH_LOGOUT,
        entity_type="session",
        entity_id=str(row.id),
        actor_user_id=row.user_id,
        details={"username": user.username if user is not None else ""},
    )
    db.commit()
