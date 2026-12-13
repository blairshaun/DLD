"""Save, resume, and submit logs.

The page layout comes from the form definition. This module applies the same
rules to every log: one draft per clinic/day/machine, server-side checks,
and a lock on submit.
"""

from __future__ import annotations

import copy
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dld.audit import write_audit
from dld.constants import (
    ACTION_FORM_DRAFT_DISCARDED,
    ACTION_FORM_DRAFT_SAVED,
    ACTION_FORM_SUBMITTED,
    ACTION_OVERRIDE_APPROVED,
    ACTION_OVERRIDE_REQUESTED,
    OVERRIDE_APPROVED,
    REPEAT_EQUIPMENT,
    REPEAT_SITE,
    ROLE_SUPERVISOR,
    ROLE_TECHNICIAN,
    STATUS_ARCHIVED,
    STATUS_DRAFT,
    STATUS_SUBMITTED,
)
from dld.db import as_utc, utcnow
from dld.form_engine import (
    FormSchema,
    Judgment,
    SchemaError,
    judge,
    parse_schema,
)
from dld.models import FormDefinition, FormSubmission, Signature, Site, User
from dld.time import local_today
from dld.training import training_block_message

WRITER_ROLES = (ROLE_TECHNICIAN, ROLE_SUPERVISOR)

STATUS_LABELS = {
    STATUS_DRAFT: "Draft",
    STATUS_SUBMITTED: "Submitted",
    STATUS_ARCHIVED: "Archived",
}


class LogError(Exception):
    """A log action the user can understand and fix."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def site_today(site: Site) -> date:
    try:
        return local_today(site.timezone)
    except ValueError as exc:
        raise LogError("This clinic's timezone is not recognized.", 500) from exc


def format_timestamp(value: datetime) -> str:
    return as_utc(value).strftime("%d %b %Y, %H:%M UTC")


def equipment_choices(site: Site) -> list[tuple[str, str]]:
    raw = (site.config or {}).get("equipment") or []
    choices: list[tuple[str, str]] = []
    if not isinstance(raw, list):
        return choices
    for item in raw:
        if not isinstance(item, dict):
            continue
        key = str(item.get("key") or "").strip()
        if not key:
            continue
        name = str(item.get("name") or key).strip() or key
        choices.append((key, name))
    return choices


def machine_name(site: Site, subject_key: str) -> str:
    if not subject_key:
        return ""
    for key, name in equipment_choices(site):
        if key == subject_key:
            return name
    return subject_key


def forms_for_site(db: Session, site: Site) -> list[FormDefinition]:
    """Active logs this clinic uses. Omitted config means every active log."""
    rows = list(
        db.scalars(
            select(FormDefinition)
            .where(FormDefinition.is_active.is_(True))
            .order_by(FormDefinition.name)
        ).all()
    )
    configured = (site.config or {}).get("required_form_codes")
    if configured is None:
        return rows
    if not isinstance(configured, list):
        return rows
    by_code = {row.code: row for row in rows}
    return [by_code[code] for code in configured if code in by_code]


def writer_block_message(
    db: Session,
    user: User,
    site: Site,
    definition: FormDefinition,
    on_date: date,
) -> str | None:
    if user.role not in WRITER_ROLES:
        return "You do not have permission to fill in logs."
    if not site.is_active:
        return "This clinic is not accepting new logs."
    return training_block_message(db, user.id, definition, on_date)


def split_posted(form: dict[str, str]) -> tuple[dict[str, str], dict[str, str]]:
    values: dict[str, str] = {}
    reasons: dict[str, str] = {}
    for key, value in form.items():
        if key.startswith("field__"):
            values[key.removeprefix("field__")] = value
        elif key.startswith("reason__"):
            reasons[key.removeprefix("reason__")] = value
    return values, reasons


def schema_for(definition: FormDefinition) -> FormSchema:
    try:
        return parse_schema(definition.field_schema)
    except SchemaError as exc:
        raise LogError(
            "This log template cannot be shown. Ask an administrator to check the form definition.",
            500,
        ) from exc


def create_or_resume(
    db: Session,
    *,
    user: User,
    site: Site,
    definition: FormDefinition,
    log_date_raw: str,
    subject_key_raw: str,
) -> tuple[FormSubmission, str]:
    """Return the log row and a notice: created, resumed, or already-submitted."""
    block = writer_block_message(db, user, site, definition, site_today(site))
    if block:
        raise LogError(block, 403)
    day = _parse_log_date(log_date_raw, site)
    subject = _resolve_subject(definition, site, subject_key_raw)
    site_id = site.id
    form_id = definition.id
    user_id = user.id
    form_code = definition.code
    version = definition.version

    official = _find_slot(db, site_id, form_id, day, subject, official=True)
    if official is not None:
        return official, "already-submitted"
    draft = _find_slot(db, site_id, form_id, day, subject, official=False)
    if draft is not None:
        return draft, "resumed"

    now = utcnow()
    row = FormSubmission(
        site_id=site_id,
        form_definition_id=form_id,
        definition_version=version,
        status=STATUS_DRAFT,
        log_date=day,
        subject_key=subject,
        data={},
        validation_results={},
        has_blocking_exception=False,
        has_pending_override=False,
        created_by=user_id,
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        official = _find_slot(db, site_id, form_id, day, subject, official=True)
        if official is not None:
            return official, "already-submitted"
        draft = _find_slot(db, site_id, form_id, day, subject, official=False)
        if draft is not None:
            return draft, "resumed"
        raise
    write_audit(
        db,
        action=ACTION_FORM_DRAFT_SAVED,
        entity_type="form_submission",
        entity_id=str(row.id),
        actor_user_id=user_id,
        site_id=site_id,
        details={
            "event": "created",
            "form_code": form_code,
            "log_date": day.isoformat(),
            "subject_key": subject,
            "fields": [],
            "out_of_range": [],
        },
    )
    return row, "created"


def save_draft(
    db: Session,
    *,
    user: User,
    site: Site,
    definition: FormDefinition,
    submission: FormSubmission,
    values: dict[str, str],
    reasons: dict[str, str],
) -> Judgment:
    _ensure_editable(db, user, site, definition, submission)
    judgment = _judge(definition, user, values, reasons, finalize=False, approve=False)
    _apply_draft(submission, definition, judgment)
    _audit_draft(db, user, site, definition, submission, judgment, submit_blocked=False)
    return judgment


def submit_log(
    db: Session,
    *,
    user: User,
    site: Site,
    definition: FormDefinition,
    submission: FormSubmission,
    values: dict[str, str],
    reasons: dict[str, str],
) -> tuple[bool, Judgment]:
    """Lock the log when the fields pass. A failed submit still keeps the draft."""
    _ensure_editable(db, user, site, definition, submission)
    preview = _judge(definition, user, values, reasons, finalize=False, approve=False)
    if not preview.can_submit:
        _apply_draft(submission, definition, preview)
        _audit_draft(db, user, site, definition, submission, preview, submit_blocked=True)
        return False, preview

    # TODO: INV-03 / US-03 also require a signature on every section with
    # requires_signature. Stroke capture and the PNG are a later change.
    # Submit currently checks fields and out-of-range reasons only.
    #
    # TODO: A supervisor correction of a submitted log is a new
    # form_submissions row with amends_submission_id and a reason
    # (data_model.md section 6.6). This engine does not create amendments.
    approve = user.role == ROLE_SUPERVISOR
    final = _judge(definition, user, values, reasons, finalize=True, approve=approve)
    now = utcnow()
    submission.data = final.data
    submission.validation_results = final.validation_results
    submission.validation_limits_snapshot = copy.deepcopy(definition.validation_limits or {})
    submission.has_blocking_exception = final.has_blocking_exception
    submission.has_pending_override = final.has_pending_override
    submission.definition_version = definition.version
    submission.status = STATUS_SUBMITTED
    submission.submitted_by = user.id
    submission.submitted_at = now
    submission.updated_at = now
    write_audit(
        db,
        action=ACTION_FORM_SUBMITTED,
        entity_type="form_submission",
        entity_id=str(submission.id),
        actor_user_id=user.id,
        site_id=site.id,
        details={
            "form_code": definition.code,
            "log_date": submission.log_date.isoformat(),
            "subject_key": submission.subject_key,
            "out_of_range": _out_of_range(final),
        },
    )
    _audit_overrides(db, user, site, submission, final)
    return True, final


def discard_draft(
    db: Session,
    *,
    user: User,
    site: Site,
    definition: FormDefinition,
    submission: FormSubmission,
) -> None:
    _ensure_editable(db, user, site, definition, submission)
    signed = db.scalar(
        select(Signature.id).where(Signature.form_submission_id == submission.id)
    )
    if signed is not None:
        raise LogError("A draft with a signature cannot be discarded.", 403)
    write_audit(
        db,
        action=ACTION_FORM_DRAFT_DISCARDED,
        entity_type="form_submission",
        entity_id=str(submission.id),
        actor_user_id=user.id,
        site_id=site.id,
        details={
            "form_code": definition.code,
            "log_date": submission.log_date.isoformat(),
            "subject_key": submission.subject_key,
        },
    )
    db.delete(submission)


def _ensure_editable(
    db: Session,
    user: User,
    site: Site,
    definition: FormDefinition,
    submission: FormSubmission,
) -> None:
    if submission.amends_submission_id is not None:
        raise LogError(
            "Amendments are not available yet. This log cannot be edited here.",
            403,
        )
    if submission.status != STATUS_DRAFT:
        raise LogError("This log is locked.", 403)
    block = writer_block_message(db, user, site, definition, site_today(site))
    if block:
        raise LogError(block, 403)


def _judge(
    definition: FormDefinition,
    user: User,
    values: dict[str, str],
    reasons: dict[str, str],
    *,
    finalize: bool,
    approve: bool,
) -> Judgment:
    schema = schema_for(definition)
    return judge(
        schema,
        definition.validation_limits,
        values,
        reasons,
        finalize=finalize,
        approve_overrides=approve,
        actor_user_id=user.id,
        now=utcnow(),
    )


def _apply_draft(
    submission: FormSubmission,
    definition: FormDefinition,
    judgment: Judgment,
) -> None:
    submission.data = judgment.data
    submission.validation_results = judgment.validation_results
    submission.validation_limits_snapshot = None
    submission.has_blocking_exception = judgment.has_blocking_exception
    submission.has_pending_override = judgment.has_pending_override
    submission.definition_version = definition.version
    submission.updated_at = utcnow()


def _audit_draft(
    db: Session,
    user: User,
    site: Site,
    definition: FormDefinition,
    submission: FormSubmission,
    judgment: Judgment,
    *,
    submit_blocked: bool,
) -> None:
    details = {
        "event": "saved",
        "form_code": definition.code,
        "log_date": submission.log_date.isoformat(),
        "subject_key": submission.subject_key,
        "fields": sorted(judgment.data.keys()),
        "out_of_range": _out_of_range(judgment),
    }
    if submit_blocked:
        details["submit_blocked"] = True
    write_audit(
        db,
        action=ACTION_FORM_DRAFT_SAVED,
        entity_type="form_submission",
        entity_id=str(submission.id),
        actor_user_id=user.id,
        site_id=site.id,
        details=details,
    )


def _audit_overrides(
    db: Session,
    user: User,
    site: Site,
    submission: FormSubmission,
    judgment: Judgment,
) -> None:
    for key, row in judgment.validation_results.items():
        if not isinstance(row, dict):
            continue
        override = row.get("override")
        if not isinstance(override, dict):
            continue
        details = {
            "field": key,
            "value": row.get("value"),
            "reason": override.get("reason"),
            "status": override.get("status"),
        }
        write_audit(
            db,
            action=ACTION_OVERRIDE_REQUESTED,
            entity_type="form_submission",
            entity_id=str(submission.id),
            actor_user_id=user.id,
            site_id=site.id,
            details=details,
        )
        if override.get("status") == OVERRIDE_APPROVED:
            write_audit(
                db,
                action=ACTION_OVERRIDE_APPROVED,
                entity_type="form_submission",
                entity_id=str(submission.id),
                actor_user_id=user.id,
                site_id=site.id,
                details=details,
            )


def _out_of_range(judgment: Judgment) -> list[str]:
    return sorted(
        key
        for key, row in judgment.validation_results.items()
        if isinstance(row, dict) and row.get("in_range") is False
    )


def _parse_log_date(raw: str, site: Site) -> date:
    text = (raw or "").strip()
    try:
        day = date.fromisoformat(text)
    except ValueError as exc:
        raise LogError("Enter a valid log date.") from exc
    today = site_today(site)
    if day > today:
        raise LogError("The log date cannot be in the future.")
    if day < site.active_from:
        start = site.active_from.strftime("%d %b %Y")
        raise LogError(f"This clinic's logs start on {start}.")
    return day


def _resolve_subject(definition: FormDefinition, site: Site, raw: str) -> str:
    key = (raw or "").strip()
    if definition.repeat_per == REPEAT_SITE:
        if key:
            raise LogError("This log covers the whole clinic, not one machine.")
        return ""
    if definition.repeat_per != REPEAT_EQUIPMENT:
        raise LogError("This log template has a bad repeat setting.", 500)
    choices = dict(equipment_choices(site))
    if not choices:
        raise LogError("No machines are set up for this clinic.")
    if key not in choices:
        raise LogError("Pick a machine for this log.")
    return key


def _find_slot(
    db: Session,
    site_id: int,
    form_id: int,
    day: date,
    subject_key: str,
    *,
    official: bool,
) -> FormSubmission | None:
    statuses = (STATUS_SUBMITTED, STATUS_ARCHIVED) if official else (STATUS_DRAFT,)
    return db.scalar(
        select(FormSubmission).where(
            FormSubmission.site_id == site_id,
            FormSubmission.form_definition_id == form_id,
            FormSubmission.log_date == day,
            FormSubmission.subject_key == subject_key,
            FormSubmission.amends_submission_id.is_(None),
            FormSubmission.status.in_(statuses),
        )
    )
