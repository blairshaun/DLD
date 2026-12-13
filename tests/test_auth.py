"""Argon2 sign-in, lockout, idle timeout, and audit rows."""

from datetime import timedelta

import pytest
from fastapi.responses import RedirectResponse
from sqlalchemy import select

from dld.auth import apply_session_cookie, hash_session_token
from dld.constants import (
    AUTH_LOCKOUT,
    AUTH_LOGIN,
    AUTH_LOGIN_FAILED,
    AUTH_LOGOUT,
    INVALID_LOGIN_MESSAGE,
    LOCKED_MESSAGE,
)
from dld.db import as_utc, utcnow
from dld.models import AuditLog, User, UserSession
from dld.settings import Settings, get_settings
from factories import make_user
from helpers import PASSWORD, csrf_from, login


def _audits(db_session, action: str) -> list[AuditLog]:
    db_session.rollback()
    return list(db_session.scalars(select(AuditLog).where(AuditLog.action == action)))


def test_security_defaults(monkeypatch: pytest.MonkeyPatch):
    for name in (
        "DLD_LOCKOUT_THRESHOLD",
        "DLD_LOCKOUT_MINUTES",
        "DLD_SESSION_IDLE_MINUTES",
        "DLD_SESSION_SECURE",
    ):
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    settings = get_settings()

    assert settings.lockout_threshold == 5
    assert settings.lockout_minutes == 15
    assert settings.session_idle_minutes == 30
    assert settings.session_secure is False


def test_session_cookie_is_http_only_and_same_site(client, db_session, password_hash):
    make_user(db_session, password_hash, username="tech")
    db_session.commit()
    response = login(client, "tech", PASSWORD)
    parts = [part.strip().lower() for part in response.headers["set-cookie"].split(";")]

    assert "httponly" in parts
    assert "samesite=lax" in parts
    assert "secure" not in parts


def test_secure_cookie_flag_can_be_turned_on():
    response = RedirectResponse(url="/", status_code=303)
    settings = Settings(
        database_url="sqlite:///./dld.db",
        session_secure=True,
        session_idle_minutes=30,
        lockout_threshold=5,
        lockout_minutes=15,
        session_cookie_name="dld_session",
        csrf_cookie_name="dld_csrf",
    )
    apply_session_cookie(response, "raw-token", settings)
    parts = [part.strip().lower() for part in response.headers["set-cookie"].split(";")]

    assert "secure" in parts
    assert "httponly" in parts
    assert "samesite=lax" in parts


def test_login_stores_argon2id_and_a_hashed_session(auth_client, db_session):
    db_session.rollback()
    user = db_session.scalars(select(User)).one()
    session_row = db_session.scalars(select(UserSession)).one()
    raw_token = auth_client.cookies.get(get_settings().session_cookie_name)

    assert user.password_hash.startswith("$argon2id$")
    assert PASSWORD not in user.password_hash
    assert session_row.token_hash == hash_session_token(raw_token)
    assert raw_token not in session_row.token_hash
    audit = db_session.scalars(select(AuditLog).where(AuditLog.action == AUTH_LOGIN)).one()
    assert audit.actor_user_id == user.id
    assert audit.entity_type == "session"
    assert audit.entity_id == str(session_row.id)


def test_login_requires_the_csrf_token(client, db_session, password_hash):
    make_user(db_session, password_hash, username="tech")
    db_session.commit()
    client.get("/login")
    response = client.post(
        "/login",
        data={"username": "tech", "password": PASSWORD, "csrf_token": "missing"},
        follow_redirects=False,
    )

    assert response.status_code == 400
    assert get_settings().session_cookie_name not in response.cookies


def test_unknown_user_and_bad_password_look_the_same(client, db_session, password_hash):
    make_user(db_session, password_hash, username="tech")
    db_session.commit()
    token = csrf_from(client.get("/login").text)
    unknown = client.post(
        "/login",
        data={"username": "nobody", "password": PASSWORD, "csrf_token": token},
        follow_redirects=False,
    )
    bad = client.post(
        "/login",
        data={"username": "tech", "password": "wrong-password", "csrf_token": token},
        follow_redirects=False,
    )

    assert unknown.status_code == 401
    assert bad.status_code == 401
    assert INVALID_LOGIN_MESSAGE in unknown.text
    assert INVALID_LOGIN_MESSAGE in bad.text
    assert get_settings().session_cookie_name not in unknown.cookies
    reasons = {row.details["reason"] for row in _audits(db_session, AUTH_LOGIN_FAILED)}
    assert reasons == {"unknown_user", "bad_password"}
    unknown_row = next(
        row for row in _audits(db_session, AUTH_LOGIN_FAILED) if row.details["reason"] == "unknown_user"
    )
    assert unknown_row.actor_user_id is None


def test_inactive_user_cannot_sign_in(client, db_session, password_hash):
    make_user(db_session, password_hash, username="tech", is_active=False)
    db_session.commit()
    token = csrf_from(client.get("/login").text)
    response = client.post(
        "/login",
        data={"username": "tech", "password": PASSWORD, "csrf_token": token},
        follow_redirects=False,
    )

    assert response.status_code == 401
    assert INVALID_LOGIN_MESSAGE in response.text
    assert _audits(db_session, AUTH_LOGIN_FAILED)[0].details["reason"] == "inactive"


def test_failed_logins_lock_the_account(client, db_session, password_hash, monkeypatch):
    monkeypatch.setenv("DLD_LOCKOUT_THRESHOLD", "3")
    get_settings.cache_clear()
    make_user(db_session, password_hash, username="tech")
    db_session.commit()
    token = csrf_from(client.get("/login").text)

    for _ in range(3):
        response = client.post(
            "/login",
            data={"username": "tech", "password": "wrong-password", "csrf_token": token},
            follow_redirects=False,
        )
        assert response.status_code == 401
        assert INVALID_LOGIN_MESSAGE in response.text

    locked = client.post(
        "/login",
        data={"username": "tech", "password": PASSWORD, "csrf_token": token},
        follow_redirects=False,
    )
    assert locked.status_code == 401
    assert LOCKED_MESSAGE in locked.text

    db_session.rollback()
    user = db_session.scalars(select(User)).one()
    assert user.failed_login_count == 3
    assert user.locked_until is not None
    remaining = as_utc(user.locked_until) - utcnow()
    assert timedelta(minutes=14) < remaining <= timedelta(minutes=15)
    assert len(_audits(db_session, AUTH_LOGIN_FAILED)) == 4
    lockouts = _audits(db_session, AUTH_LOCKOUT)
    assert len(lockouts) == 1
    assert lockouts[0].actor_user_id == user.id
    assert lockouts[0].details["failed_login_count"] == 3


def test_expired_lock_allows_sign_in(client, db_session, password_hash):
    user = make_user(db_session, password_hash, username="tech")
    user.failed_login_count = 5
    user.locked_until = utcnow() - timedelta(minutes=1)
    db_session.commit()

    login(client, "tech", PASSWORD)
    db_session.expire_all()
    refreshed = db_session.scalars(select(User)).one()

    assert refreshed.failed_login_count == 0
    assert refreshed.locked_until is None
    assert client.get("/").status_code == 200
    assert _audits(db_session, AUTH_LOGIN)


def test_idle_session_expires_after_thirty_minutes(auth_client, db_session):
    assert get_settings().session_idle_minutes == 30
    db_session.rollback()
    row = db_session.scalars(select(UserSession)).one()
    row.last_activity_at = utcnow() - timedelta(minutes=29)
    db_session.commit()

    assert auth_client.get("/").status_code == 200
    db_session.expire_all()
    row = db_session.scalars(select(UserSession)).one()
    assert utcnow() - as_utc(row.last_activity_at) < timedelta(minutes=1)

    row.last_activity_at = utcnow() - timedelta(minutes=31)
    db_session.commit()
    expired = auth_client.get("/", follow_redirects=False)

    assert expired.status_code == 303
    assert expired.headers["location"] == "/login"


def test_logout_revokes_the_server_session(auth_client, db_session):
    settings = get_settings()
    saved = auth_client.cookies.get(settings.session_cookie_name)
    page = auth_client.get("/")
    response = auth_client.post(
        "/logout",
        data={"csrf_token": csrf_from(page.text)},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    db_session.rollback()
    row = db_session.scalars(select(UserSession)).one()
    assert row.revoked_at is not None
    assert len(_audits(db_session, AUTH_LOGOUT)) == 1

    auth_client.cookies.set(settings.session_cookie_name, saved, domain="testserver")
    again = auth_client.get("/", follow_redirects=False)
    assert again.status_code == 303
    assert again.headers["location"] == "/login"
