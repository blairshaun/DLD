"""Migration, columns, checks, and partial indexes."""

from datetime import date, timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError

from dld.db import Base, as_utc, init_engine, utcnow
from dld.models import User
from factories import (
    make_form,
    make_session,
    make_site,
    make_submission,
    make_training,
    make_user,
    make_assignment,
)

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_COLUMNS = {
    "sites": {
        "id",
        "code",
        "name",
        "timezone",
        "active_from",
        "is_active",
        "config",
        "created_at",
        "updated_at",
    },
    "users": {
        "id",
        "username",
        "display_name",
        "password_hash",
        "role",
        "is_active",
        "failed_login_count",
        "locked_until",
        "created_at",
        "updated_at",
    },
    "user_sites": {
        "id",
        "user_id",
        "site_id",
        "assigned_by",
        "assigned_at",
        "revoked_at",
        "revoked_by",
    },
    "training_records": {
        "id",
        "user_id",
        "activity_code",
        "activity_name",
        "completed_on",
        "expires_on",
        "recorded_by",
        "recorded_at",
        "supersedes_id",
        "note",
        "superseded_at",
    },
    "form_definitions": {
        "id",
        "code",
        "name",
        "version",
        "cadence",
        "repeat_per",
        "template_name",
        "field_schema",
        "validation_limits",
        "training_activity_code",
        "training_activity_name",
        "training_validity_days",
        "training_gated_action",
        "is_active",
        "created_at",
        "updated_at",
    },
    "form_submissions": {
        "id",
        "site_id",
        "form_definition_id",
        "definition_version",
        "amends_submission_id",
        "amendment_reason",
        "status",
        "log_date",
        "subject_key",
        "data",
        "validation_limits_snapshot",
        "validation_results",
        "has_blocking_exception",
        "has_pending_override",
        "created_by",
        "created_at",
        "updated_at",
        "submitted_by",
        "submitted_at",
        "archived_at",
    },
    "signatures": {
        "id",
        "form_submission_id",
        "user_id",
        "signer_display_name",
        "kind",
        "section_key",
        "signed_at",
        "stroke_data",
        "rendered_png",
        "image_media_type",
        "training_record_id",
        "authorization_snapshot",
        "replaces_signature_id",
    },
    "audit_logs": {
        "id",
        "occurred_at",
        "recorded_at",
        "actor_user_id",
        "action",
        "entity_type",
        "entity_id",
        "site_id",
        "details",
    },
    "user_sessions": {
        "id",
        "user_id",
        "token_hash",
        "created_at",
        "last_activity_at",
        "revoked_at",
    },
}

PARTIAL_INDEXES = {
    "uq_user_sites_current": "revoked_at IS NULL",
    "uq_training_records_current": "superseded_at IS NULL",
    "uq_form_submissions_official_slot": "status IN ('submitted', 'archived')",
    "uq_form_submissions_draft_slot": "status = 'draft'",
    "uq_form_submissions_draft_amendment": "amends_submission_id IS NOT NULL",
    "uq_signatures_replaces": "replaces_signature_id IS NOT NULL",
    "ix_user_sessions_active_user": "revoked_at IS NULL",
    "ix_form_submissions_pending_override": "has_pending_override = 1",
    "ix_form_submissions_blocking_exception": "has_blocking_exception = 1",
}


def test_migration_creates_the_phase_1_tables(engine):
    inspector = inspect(engine)
    for table, columns in REQUIRED_COLUMNS.items():
        assert inspector.has_table(table)
        found = {column["name"] for column in inspector.get_columns(table)}
        assert columns <= found


def test_database_columns_match_the_models(engine):
    inspector = inspect(engine)
    for table in Base.metadata.sorted_tables:
        found = {column["name"] for column in inspector.get_columns(table.name)}
        expected = {column.name for column in table.columns}
        assert found == expected


def test_partial_indexes_and_triggers_exist(engine):
    with engine.connect() as connection:
        for name, predicate in PARTIAL_INDEXES.items():
            sql = connection.execute(
                text("SELECT sql FROM sqlite_master WHERE type = 'index' AND name = :name"),
                {"name": name},
            ).scalar_one()
            assert sql is not None
            assert "UNIQUE" in sql.upper() or name.startswith("ix_")
            assert predicate in sql
        triggers = set(
            connection.execute(
                text("SELECT name FROM sqlite_master WHERE type = 'trigger'")
            ).scalars()
        )
    expected = {
        "form_submissions_guard_update",
        "form_submissions_guard_delete",
        "signatures_guard_update",
        "signatures_guard_delete",
        "audit_logs_guard_update",
        "audit_logs_guard_delete",
        "training_records_guard_update",
        "training_records_guard_delete",
    }
    assert expected <= triggers


def test_migration_downgrades_and_upgrades_again(database_url):
    config = Config(str(ROOT / "alembic.ini"))
    command.downgrade(config, "base")
    engine = init_engine()
    assert inspect(engine).has_table("users") is False
    command.upgrade(config, "head")
    assert inspect(engine).has_table("user_sessions") is True


def test_foreign_keys_are_enforced(db_session, password_hash):
    assert db_session.execute(text("PRAGMA foreign_keys")).scalar_one() == 1
    user = make_user(db_session, password_hash)
    make_session(db_session, user)
    db_session.commit()
    with pytest.raises(IntegrityError):
        db_session.execute(text("DELETE FROM users WHERE id = :id"), {"id": user.id})
        db_session.commit()
    db_session.rollback()


def test_timestamps_round_trip_as_utc(db_session, password_hash):
    user = make_user(db_session, password_hash)
    db_session.commit()
    db_session.refresh(user)
    assert as_utc(user.created_at).utcoffset() == timedelta(0)


def test_role_and_form_checks(db_session, password_hash):
    user = make_user(db_session, password_hash)
    db_session.commit()
    with pytest.raises(IntegrityError):
        db_session.add(
            User(
                username="bad-role",
                display_name="Bad",
                password_hash=password_hash,
                role="manager",
                is_active=True,
                failed_login_count=0,
                created_at=utcnow(),
                updated_at=utcnow(),
            )
        )
        db_session.commit()
    db_session.rollback()

    site = make_site(db_session)
    form = make_form(db_session)
    original = make_submission(db_session, site=site, form=form, user=user, status="submitted")
    db_session.commit()
    with pytest.raises(IntegrityError):
        make_submission(
            db_session,
            site=site,
            form=form,
            user=user,
            status="draft",
            amends=original,
            reason="   ",
        )
        db_session.commit()
    db_session.rollback()


def test_one_current_site_assignment_and_one_official_log(db_session, password_hash):
    admin = make_user(db_session, password_hash, username="admin", role="administrator")
    site = make_site(db_session)
    form = make_form(db_session)
    first = make_assignment(db_session, admin, site, admin)
    db_session.commit()
    with pytest.raises(IntegrityError):
        make_assignment(db_session, admin, site, admin)
        db_session.commit()
    db_session.rollback()

    admin_id = admin.id
    with db_session.no_autoflush:
        first.revoked_at = utcnow()
        first.revoked_by = admin_id
    db_session.commit()
    make_assignment(db_session, admin, site, admin)
    db_session.commit()

    make_submission(db_session, site=site, form=form, user=admin, status="submitted")
    db_session.commit()
    with pytest.raises(IntegrityError):
        make_submission(db_session, site=site, form=form, user=admin, status="archived")
        db_session.commit()
    db_session.rollback()

    draft = make_submission(db_session, site=site, form=form, user=admin, status="draft")
    db_session.commit()
    assert draft.id is not None


def test_one_current_training_row_and_one_draft_amendment(db_session, password_hash):
    user = make_user(db_session, password_hash)
    make_training(db_session, user, user)
    db_session.commit()
    with pytest.raises(IntegrityError):
        make_training(db_session, user, user)
        db_session.commit()
    db_session.rollback()

    with pytest.raises(IntegrityError):
        today = date.today()
        from dld.models import TrainingRecord

        db_session.add(
            TrainingRecord(
                id=50,
                user_id=user.id,
                activity_code="other_activity",
                activity_name="Other",
                completed_on=today,
                expires_on=today + timedelta(days=365),
                recorded_by=user.id,
                recorded_at=utcnow(),
                supersedes_id=50,
            )
        )
        db_session.commit()
    db_session.rollback()

    site = make_site(db_session)
    form = make_form(db_session, code="cwp_water", name="CWP Daily Water Log")
    original = make_submission(db_session, site=site, form=form, user=user, status="submitted")
    make_submission(
        db_session,
        site=site,
        form=form,
        user=user,
        status="draft",
        amends=original,
        reason="Corrected the reading",
    )
    db_session.commit()
    with pytest.raises(IntegrityError):
        make_submission(
            db_session,
            site=site,
            form=form,
            user=user,
            status="draft",
            amends=original,
            reason="A second draft",
        )
        db_session.commit()


def test_training_dates_must_move_forward(db_session, password_hash):
    user = make_user(db_session, password_hash)
    db_session.commit()
    today = date.today()
    from dld.models import TrainingRecord

    db_session.add(
        TrainingRecord(
            user_id=user.id,
            activity_code="total_chlorine_log",
            activity_name="Total Chlorine Log",
            completed_on=today,
            expires_on=today,
            recorded_by=user.id,
            recorded_at=utcnow(),
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
    assert db_session.scalars(select(User)).one().id == user.id
