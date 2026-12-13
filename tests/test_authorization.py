"""Role checks and current site assignments."""

from types import SimpleNamespace

import pytest
from fastapi import Depends, HTTPException

from dld.auth import ensure_role, require_roles
from dld.db import utcnow
from dld.main import app
from factories import make_assignment, make_site, make_user
from helpers import PASSWORD, login


def test_role_helper_rejects_and_allows():
    technician = SimpleNamespace(role="technician")
    supervisor = SimpleNamespace(role="supervisor")

    with pytest.raises(HTTPException) as denied:
        ensure_role(technician, "administrator")
    assert denied.value.status_code == 403
    ensure_role(supervisor, "supervisor", "administrator")
    ensure_role(technician, "technician", "supervisor", "administrator")


@pytest.fixture
def admin_probe(client):
    path = "/probes/admin"

    @app.get(path)
    def probe(user=Depends(require_roles("administrator"))):
        return {"role": user.role}

    yield path
    app.router.routes[:] = [
        route for route in app.router.routes if getattr(route, "path", None) != path
    ]


def test_anonymous_role_check_asks_for_sign_in(client, admin_probe):
    response = client.get(admin_probe)
    assert response.status_code == 401


def test_technician_cannot_open_an_administrator_route(client, db_session, password_hash, admin_probe):
    make_user(db_session, password_hash, username="tech", role="technician")
    db_session.commit()
    login(client, "tech", PASSWORD)

    response = client.get(admin_probe)

    assert response.status_code == 403


def test_administrator_can_open_an_administrator_route(client, db_session, password_hash, admin_probe):
    make_user(
        db_session,
        password_hash,
        username="admin",
        role="administrator",
        display_name="Admin User",
    )
    db_session.commit()
    login(client, "admin", PASSWORD)

    response = client.get(admin_probe)

    assert response.status_code == 200
    assert response.json()["role"] == "administrator"


def test_site_page_is_limited_to_current_assignments(client, db_session, password_hash):
    admin = make_user(
        db_session,
        password_hash,
        username="admin",
        role="administrator",
        display_name="Admin User",
    )
    tech = make_user(db_session, password_hash, username="tech", role="technician")
    clinic_a = make_site(db_session, code="clinic-a", name="Clinic A")
    clinic_b = make_site(db_session, code="clinic-b", name="Clinic B")
    assignment = make_assignment(db_session, tech, clinic_a, admin)
    db_session.commit()
    login(client, "tech", PASSWORD)

    allowed = client.get(f"/sites/{clinic_a.id}")
    denied = client.get(f"/sites/{clinic_b.id}")
    missing = client.get("/sites/9999")
    home = client.get("/")

    assert allowed.status_code == 200
    assert "Clinic A" in allowed.text
    assert denied.status_code == 403
    assert missing.status_code == 403
    assert "Clinic A" in home.text
    assert "Clinic B" not in home.text

    assignment.revoked_at = utcnow()
    assignment.revoked_by = admin.id
    db_session.commit()
    after_revoke = client.get(f"/sites/{clinic_a.id}", follow_redirects=False)

    assert after_revoke.status_code == 403


def test_administrator_still_needs_a_site_assignment(client, db_session, password_hash):
    make_user(db_session, password_hash, username="admin", role="administrator")
    clinic = make_site(db_session, code="clinic-a", name="Clinic A")
    db_session.commit()
    login(client, "admin", PASSWORD)

    response = client.get(f"/sites/{clinic.id}")

    assert response.status_code == 403
    assert "You do not have access to this site." in response.text
