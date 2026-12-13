"""Database triggers and the application guards for stored records."""

import json
from datetime import date

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from dld.db import utcnow
from dld.integrity import RecordImmutableError
from factories import (
    make_audit,
    make_form,
    make_signature,
    make_site,
    make_submission,
    make_training,
    make_user,
)


def _reject_sql(db_session, sql: str, params: dict, message: str) -> None:
    with pytest.raises(IntegrityError, match=message):
        db_session.execute(text(sql), params)
        db_session.commit()
    db_session.rollback()


def _override(status: str = "pending_review", value: float = 1.5, reviewer: int | None = None) -> dict:
    return {
        "chlorine": {
            "value": value,
            "in_range": False,
            "override": {
                "reason": "Meter was recalibrated",
                "status": status,
                "requested_by": 1,
                "requested_at": "2026-12-13T12:00:00+00:00",
                "reviewed_by": reviewer,
                "reviewed_at": None if reviewer is None else "2026-12-13T13:00:00+00:00",
            },
        }
    }


def test_draft_can_change_then_submit_and_archive(db_session, password_hash):
    user = make_user(db_session, password_hash)
    site = make_site(db_session)
    form = make_form(db_session)
    draft = make_submission(db_session, site=site, form=form, user=user)
    draft.data = {"reading": "1.4"}
    db_session.commit()

    now = utcnow()
    draft.status = "submitted"
    draft.submitted_by = user.id
    draft.submitted_at = now
    draft.validation_limits_snapshot = {"reading": {"max": 2}}
    draft.validation_results = _override()
    draft.has_pending_override = True
    draft.updated_at = now
    db_session.commit()

    reviewed = _override(status="approved", reviewer=user.id)
    draft.validation_results = reviewed
    draft.has_pending_override = False
    draft.updated_at = utcnow()
    db_session.commit()
    assert draft.validation_results["chlorine"]["override"]["status"] == "approved"

    draft.status = "archived"
    draft.archived_at = utcnow()
    draft.updated_at = utcnow()
    db_session.commit()
    assert draft.status == "archived"


def test_submitted_reading_cannot_change(db_session, password_hash):
    user = make_user(db_session, password_hash)
    site = make_site(db_session)
    form = make_form(db_session)
    submitted = make_submission(
        db_session,
        site=site,
        form=form,
        user=user,
        status="submitted",
        validation_results=_override(),
        has_pending_override=True,
    )
    db_session.commit()

    submitted.data = {"reading": "9.0"}
    with pytest.raises(RecordImmutableError, match="submitted form data cannot change"):
        db_session.commit()
    db_session.rollback()

    changed = _override(value=9.0)
    _reject_sql(
        db_session,
        "UPDATE form_submissions SET validation_results = :results WHERE id = :id",
        {"id": submitted.id, "results": json.dumps(changed)},
        "override review cannot change the recorded reading",
    )
    _reject_sql(
        db_session,
        "UPDATE form_submissions SET data = :data WHERE id = :id",
        {"id": submitted.id, "data": json.dumps({"reading": "9"})},
        "submitted form data cannot change",
    )
    _reject_sql(
        db_session,
        "UPDATE form_submissions SET status = 'draft', submitted_by = NULL, submitted_at = NULL, "
        "validation_limits_snapshot = NULL WHERE id = :id",
        {"id": submitted.id},
        "submitted submissions cannot return to draft",
    )


def test_archive_and_delete_rules(db_session, password_hash):
    user = make_user(db_session, password_hash)
    site = make_site(db_session)
    form = make_form(db_session)
    submitted = make_submission(db_session, site=site, form=form, user=user, status="submitted")
    signed_draft = make_submission(
        db_session,
        site=site,
        form=form,
        user=user,
        status="draft",
        log_date=date(2026, 12, 14),
    )
    make_signature(db_session, signed_draft, user)
    plain_draft = make_submission(
        db_session,
        site=site,
        form=form,
        user=user,
        status="draft",
        log_date=date(2026, 12, 15),
    )
    db_session.commit()

    archived_at = utcnow().isoformat()
    db_session.execute(
        text(
            "UPDATE form_submissions SET status = 'archived', archived_at = :archived_at "
            "WHERE id = :id"
        ),
        {"id": submitted.id, "archived_at": archived_at},
    )
    db_session.commit()

    _reject_sql(
        db_session,
        "UPDATE form_submissions SET data = :data WHERE id = :id",
        {"id": submitted.id, "data": json.dumps({"reading": "nope"})},
        "submitted form data cannot change",
    )
    _reject_sql(
        db_session,
        "DELETE FROM form_submissions WHERE id = :id",
        {"id": submitted.id},
        "only draft submissions can be deleted",
    )
    _reject_sql(
        db_session,
        "DELETE FROM form_submissions WHERE id = :id",
        {"id": signed_draft.id},
        "a draft with signatures cannot be deleted",
    )

    db_session.execute(
        text("DELETE FROM form_submissions WHERE id = :id"),
        {"id": plain_draft.id},
    )
    db_session.commit()

    with pytest.raises(RecordImmutableError, match="only draft submissions can be deleted"):
        db_session.delete(submitted)
        db_session.commit()


def test_signatures_and_audit_logs_are_immutable(db_session, password_hash):
    user = make_user(db_session, password_hash)
    site = make_site(db_session)
    form = make_form(db_session)
    draft = make_submission(db_session, site=site, form=form, user=user)
    signature = make_signature(db_session, draft, user)
    audit = make_audit(db_session, user)
    db_session.commit()

    signature.section_key = "other"
    with pytest.raises(RecordImmutableError, match="signatures are immutable"):
        db_session.commit()
    db_session.rollback()

    _reject_sql(
        db_session,
        "UPDATE signatures SET section_key = 'other' WHERE id = :id",
        {"id": signature.id},
        "signatures are immutable",
    )
    _reject_sql(
        db_session,
        "DELETE FROM signatures WHERE id = :id",
        {"id": signature.id},
        "signatures are immutable",
    )
    audit.action = "auth.logout"
    with pytest.raises(RecordImmutableError, match="audit logs are immutable"):
        db_session.commit()
    db_session.rollback()
    _reject_sql(
        db_session,
        "DELETE FROM audit_logs WHERE id = :id",
        {"id": audit.id},
        "audit logs are immutable",
    )


def test_training_rows_can_only_be_marked_superseded(db_session, password_hash):
    user = make_user(db_session, password_hash)
    record = make_training(db_session, user, user)
    db_session.commit()

    record.note = "changed"
    with pytest.raises(RecordImmutableError, match="training records may only set superseded_at"):
        db_session.commit()
    db_session.rollback()

    record.superseded_at = utcnow()
    db_session.commit()
    assert record.superseded_at is not None

    _reject_sql(
        db_session,
        "UPDATE training_records SET activity_name = 'Renamed' WHERE id = :id",
        {"id": record.id},
        "training records may only set superseded_at",
    )
    _reject_sql(
        db_session,
        "DELETE FROM training_records WHERE id = :id",
        {"id": record.id},
        "training records cannot be deleted",
    )


def test_site_id_cannot_change_on_a_draft(db_session, password_hash):
    user = make_user(db_session, password_hash)
    site = make_site(db_session)
    other = make_site(db_session, code="clinic-b", name="Clinic B")
    form = make_form(db_session)
    draft = make_submission(db_session, site=site, form=form, user=user)
    db_session.commit()
    _reject_sql(
        db_session,
        "UPDATE form_submissions SET site_id = :site_id WHERE id = :id",
        {"id": draft.id, "site_id": other.id},
        "site_id cannot change",
    )
