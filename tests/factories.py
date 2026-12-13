"""Rows that satisfy the Phase 1 checks."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy.orm import Session

from dld.db import utcnow
from dld.models import (
    AuditLog,
    FormDefinition,
    FormSubmission,
    Signature,
    Site,
    TrainingRecord,
    User,
    UserSession,
    UserSite,
)


def make_site(db: Session, code: str = "clinic-a", name: str = "Clinic A") -> Site:
    now = utcnow()
    site = Site(
        code=code,
        name=name,
        timezone="America/Chicago",
        active_from=date(2026, 1, 1),
        is_active=True,
        config={},
        created_at=now,
        updated_at=now,
    )
    db.add(site)
    db.flush()
    return site


def make_user(
    db: Session,
    password_hash: str,
    *,
    username: str = "tech",
    role: str = "technician",
    display_name: str = "Tech User",
    is_active: bool = True,
) -> User:
    now = utcnow()
    user = User(
        username=username,
        display_name=display_name,
        password_hash=password_hash,
        role=role,
        is_active=is_active,
        failed_login_count=0,
        created_at=now,
        updated_at=now,
    )
    db.add(user)
    db.flush()
    return user


def make_form(
    db: Session,
    *,
    code: str = "chlorine",
    name: str = "Chlorine Log",
    repeat_per: str = "site",
    training: bool = False,
) -> FormDefinition:
    now = utcnow()
    form = FormDefinition(
        code=code,
        name=name,
        version=1,
        cadence="daily",
        repeat_per=repeat_per,
        template_name=f"{code}.html",
        field_schema={"sections": [], "fields": []},
        validation_limits={},
        training_activity_code=f"{code}_training" if training else None,
        training_activity_name=name if training else None,
        training_validity_days=365 if training else None,
        training_gated_action="checks_and_initials" if training else None,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add(form)
    db.flush()
    return form


def make_submission(
    db: Session,
    *,
    site: Site,
    form: FormDefinition,
    user: User,
    status: str = "draft",
    log_date: date | None = None,
    subject_key: str = "",
    data: dict | None = None,
    amends: FormSubmission | None = None,
    reason: str | None = None,
    validation_results: dict | None = None,
    has_blocking_exception: bool = False,
    has_pending_override: bool = False,
) -> FormSubmission:
    now = utcnow()
    row = FormSubmission(
        site_id=site.id,
        form_definition_id=form.id,
        definition_version=form.version,
        amends_submission_id=None if amends is None else amends.id,
        amendment_reason=reason,
        status=status,
        log_date=log_date or date(2026, 12, 13),
        subject_key=subject_key,
        data={"reading": "1.0"} if data is None else data,
        validation_limits_snapshot=None if status == "draft" else {"reading": {"max": 2}},
        validation_results=validation_results,
        has_blocking_exception=has_blocking_exception,
        has_pending_override=has_pending_override,
        created_by=user.id,
        created_at=now,
        updated_at=now,
        submitted_by=None if status == "draft" else user.id,
        submitted_at=None if status == "draft" else now,
        archived_at=now if status == "archived" else None,
    )
    db.add(row)
    db.flush()
    return row


def make_signature(db: Session, submission: FormSubmission, user: User) -> Signature:
    signature = Signature(
        form_submission_id=submission.id,
        user_id=user.id,
        signer_display_name=user.display_name,
        kind="signature",
        section_key="main",
        signed_at=utcnow(),
        stroke_data={"format": "svg", "viewBox": "0 0 600 200", "strokes": ["M10 80 L40 40"]},
        rendered_png=b"\x89PNG-demo",
        authorization_snapshot={
            "role": user.role,
            "site_id": submission.site_id,
            "training_required": False,
            "activity_code": None,
            "training_record_id": None,
            "completed_on": None,
            "expires_on": None,
            "training_valid": None,
        },
    )
    db.add(signature)
    db.flush()
    return signature


def make_assignment(db: Session, user: User, site: Site, assigned_by: User) -> UserSite:
    row = UserSite(
        user_id=user.id,
        site_id=site.id,
        assigned_by=assigned_by.id,
        assigned_at=utcnow(),
    )
    db.add(row)
    db.flush()
    return row


def make_training(db: Session, user: User, recorded_by: User, activity_code: str = "total_chlorine_log") -> TrainingRecord:
    today = date.today()
    row = TrainingRecord(
        user_id=user.id,
        activity_code=activity_code,
        activity_name="Total Chlorine Log",
        completed_on=today,
        expires_on=today + timedelta(days=365),
        recorded_by=recorded_by.id,
        recorded_at=utcnow(),
    )
    db.add(row)
    db.flush()
    return row


def make_session(db: Session, user: User, token_hash: str = "a" * 64) -> UserSession:
    now = utcnow()
    row = UserSession(
        user_id=user.id,
        token_hash=token_hash,
        created_at=now,
        last_activity_at=now,
    )
    db.add(row)
    db.flush()
    return row


def make_audit(db: Session, user: User) -> AuditLog:
    now = utcnow()
    row = AuditLog(
        occurred_at=now,
        recorded_at=now,
        actor_user_id=user.id,
        action="auth.login",
        entity_type="session",
        entity_id="1",
        details={},
    )
    db.add(row)
    db.flush()
    return row
