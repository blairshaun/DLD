"""Create the demo clinic, forms, and accounts used for local sign-in.

Run after the migration:

    python -m dld.seed
"""

from __future__ import annotations

import sys
from datetime import date, timedelta

from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from dld.constants import (
    ACTIVITY_CWP_WATER,
    ACTIVITY_TOTAL_CHLORINE,
    CADENCE_DAILY,
    REPEAT_EQUIPMENT,
    REPEAT_SITE,
    ROLE_ADMINISTRATOR,
    ROLE_SUPERVISOR,
    ROLE_TECHNICIAN,
    TRAINING_GATED_ACTION,
    TRAINING_VALIDITY_DAYS,
)
from dld.db import get_sessionmaker, init_engine, utcnow
from dld.forms import FORM_CATALOG
from dld.integrity import install_integrity_guards
from dld.models import FormDefinition, Site, TrainingRecord, User, UserSite
from dld.passwords import hash_password

DEMO_SITE_CODE = "demo"
DEMO_SITE_NAME = "Demo Clinic"
DEMO_TIMEZONE = "America/Chicago"

DEMO_USERS: tuple[dict[str, str], ...] = (
    {
        "username": "tech",
        "password": "tech-demo-1",
        "display_name": "Demo Technician",
        "role": ROLE_TECHNICIAN,
    },
    {
        "username": "supervisor",
        "password": "supervisor-demo-1",
        "display_name": "Demo Supervisor",
        "role": ROLE_SUPERVISOR,
    },
    {
        "username": "admin",
        "password": "admin-demo-1",
        "display_name": "Demo Administrator",
        "role": ROLE_ADMINISTRATOR,
    },
)

_FORM_DETAILS: dict[str, dict] = {
    "chlorine": {
        "repeat_per": REPEAT_SITE,
        "template_name": "chlorine.html",
        "training_activity_code": ACTIVITY_TOTAL_CHLORINE,
        "training_activity_name": "Total Chlorine Log",
        "training_validity_days": TRAINING_VALIDITY_DAYS,
        "training_gated_action": TRAINING_GATED_ACTION,
    },
    "machine_disinfection": {
        "repeat_per": REPEAT_EQUIPMENT,
        "template_name": "machine_disinfection.html",
        "training_activity_code": None,
        "training_activity_name": None,
        "training_validity_days": None,
        "training_gated_action": None,
    },
    "cwp_water": {
        "repeat_per": REPEAT_SITE,
        "template_name": "cwp_water.html",
        "training_activity_code": ACTIVITY_CWP_WATER,
        "training_activity_name": "CWP Daily Water Log",
        "training_validity_days": TRAINING_VALIDITY_DAYS,
        "training_gated_action": TRAINING_GATED_ACTION,
    },
}

_ACTIVITIES = (
    (ACTIVITY_TOTAL_CHLORINE, "Total Chlorine Log"),
    (ACTIVITY_CWP_WATER, "CWP Daily Water Log"),
)


def _field_schema(label: str) -> dict:
    return {
        "sections": [{"key": "main", "label": label, "requires_signature": True}],
        "fields": [],
    }


def seed(db: Session) -> None:
    """Insert the demo clinic data. Running it again does not duplicate rows."""
    now = utcnow()
    site = db.scalar(select(Site).where(Site.code == DEMO_SITE_CODE))
    if site is None:
        site = Site(
            code=DEMO_SITE_CODE,
            name=DEMO_SITE_NAME,
            timezone=DEMO_TIMEZONE,
            active_from=date.today(),
            is_active=True,
            config={
                "required_form_codes": [form["id"] for form in FORM_CATALOG],
                "equipment": [{"key": "station-1", "name": "Station 1"}],
            },
            created_at=now,
            updated_at=now,
        )
        db.add(site)
        db.flush()

    for form in FORM_CATALOG:
        existing = db.scalar(select(FormDefinition).where(FormDefinition.code == form["id"]))
        if existing is not None:
            continue
        details = _FORM_DETAILS[form["id"]]
        db.add(
            FormDefinition(
                code=form["id"],
                name=form["name"],
                version=1,
                cadence=CADENCE_DAILY,
                repeat_per=details["repeat_per"],
                template_name=details["template_name"],
                field_schema=_field_schema(form["name"]),
                validation_limits={},
                training_activity_code=details["training_activity_code"],
                training_activity_name=details["training_activity_name"],
                training_validity_days=details["training_validity_days"],
                training_gated_action=details["training_gated_action"],
                is_active=True,
                created_at=now,
                updated_at=now,
            )
        )
    db.flush()

    users: dict[str, User] = {}
    for spec in DEMO_USERS:
        user = db.scalar(select(User).where(User.username == spec["username"]))
        if user is None:
            user = User(
                username=spec["username"],
                display_name=spec["display_name"],
                password_hash=hash_password(spec["password"]),
                role=spec["role"],
                is_active=True,
                failed_login_count=0,
                created_at=now,
                updated_at=now,
            )
            db.add(user)
            db.flush()
        users[spec["username"]] = user

    admin = users["admin"]
    for user in users.values():
        current = db.scalar(
            select(UserSite).where(
                UserSite.user_id == user.id,
                UserSite.site_id == site.id,
                UserSite.revoked_at.is_(None),
            )
        )
        if current is None:
            db.add(
                UserSite(
                    user_id=user.id,
                    site_id=site.id,
                    assigned_by=admin.id,
                    assigned_at=now,
                )
            )

    completed_on = date.today()
    expires_on = completed_on + timedelta(days=TRAINING_VALIDITY_DAYS)
    for user in users.values():
        for activity_code, activity_name in _ACTIVITIES:
            current = db.scalar(
                select(TrainingRecord).where(
                    TrainingRecord.user_id == user.id,
                    TrainingRecord.activity_code == activity_code,
                    TrainingRecord.superseded_at.is_(None),
                )
            )
            if current is not None:
                continue
            db.add(
                TrainingRecord(
                    user_id=user.id,
                    activity_code=activity_code,
                    activity_name=activity_name,
                    completed_on=completed_on,
                    expires_on=expires_on,
                    recorded_by=admin.id,
                    recorded_at=now,
                )
            )


def _print_accounts() -> None:
    print("Demo clinic is ready. Sign in at http://127.0.0.1:8000")
    print()
    print("Username      Password              Role")
    for spec in DEMO_USERS:
        print(f"{spec['username']:<13} {spec['password']:<21} {spec['role']}")


def main() -> int:
    install_integrity_guards()
    engine = init_engine()
    if not inspect(engine).has_table("users"):
        print(
            "The database has no tables yet. From the project root run: alembic upgrade head",
            file=sys.stderr,
        )
        return 1
    db = get_sessionmaker()()
    try:
        seed(db)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    _print_accounts()
    return 0


if __name__ == "__main__":
    sys.exit(main())
