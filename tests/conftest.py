"""Database and signed-in client fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from dld.db import dispose_engine, get_sessionmaker, init_engine
from dld.integrity import install_integrity_guards
from dld.main import app
from dld.passwords import hash_password
from dld.settings import get_settings
from factories import make_user
from helpers import PASSWORD, login

ROOT = Path(__file__).resolve().parents[1]

install_integrity_guards()


@pytest.fixture(scope="session")
def password_hash() -> str:
    return hash_password(PASSWORD)


@pytest.fixture
def database_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    url = f"sqlite:///{tmp_path / 'test.db'}"
    monkeypatch.setenv("DLD_DATABASE_URL", url)
    get_settings.cache_clear()
    dispose_engine()
    command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
    yield url
    dispose_engine()
    get_settings.cache_clear()


@pytest.fixture
def engine(database_url: str):
    return init_engine()


@pytest.fixture
def db_session(database_url: str):
    init_engine()
    session = get_sessionmaker()()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def client(database_url: str):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def auth_client(client: TestClient, db_session, password_hash: str):
    make_user(
        db_session,
        password_hash,
        username="tech",
        role="technician",
        display_name="Demo Technician",
    )
    db_session.commit()
    login(client, "tech", PASSWORD)
    return client
