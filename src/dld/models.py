"""SQLAlchemy models for the Phase 1 data model."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    false,
    text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from dld.db import TZDateTime, Base, utcnow

_SUBMISSION_STATE = """
status IN ('draft', 'submitted', 'archived')
AND (
    (
        status = 'draft'
        AND submitted_by IS NULL
        AND submitted_at IS NULL
        AND archived_at IS NULL
    )
    OR (
        status = 'submitted'
        AND submitted_by IS NOT NULL
        AND submitted_at IS NOT NULL
        AND validation_limits_snapshot IS NOT NULL
        AND archived_at IS NULL
    )
    OR (
        status = 'archived'
        AND submitted_by IS NOT NULL
        AND submitted_at IS NOT NULL
        AND validation_limits_snapshot IS NOT NULL
        AND archived_at IS NOT NULL
    )
)
"""

_AMENDMENT_SHAPE = """
(
    amends_submission_id IS NULL
    AND amendment_reason IS NULL
)
OR (
    amends_submission_id IS NOT NULL
    AND amendment_reason IS NOT NULL
    AND length(trim(amendment_reason)) > 0
)
"""

_TRAINING_COLUMNS = """
(
    training_activity_code IS NULL
    AND training_activity_name IS NULL
    AND training_validity_days IS NULL
    AND training_gated_action IS NULL
)
OR (
    training_activity_code IS NOT NULL
    AND training_activity_name IS NOT NULL
    AND training_validity_days IS NOT NULL
    AND training_gated_action IS NOT NULL
)
"""


class Site(Base):
    __tablename__ = "sites"
    __table_args__ = (UniqueConstraint("code", name="uq_sites_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    active_from: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    config: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict, server_default=text("'{}'")
    )
    created_at: Mapped[datetime] = mapped_column(TZDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(TZDateTime, nullable=False, default=utcnow)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("username", name="uq_users_username"),
        CheckConstraint(
            "role IN ('technician', 'supervisor', 'administrator')",
            name="ck_users_role",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(128), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    failed_login_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    locked_until: Mapped[datetime | None] = mapped_column(TZDateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(TZDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(TZDateTime, nullable=False, default=utcnow)


class UserSite(Base):
    __tablename__ = "user_sites"
    __table_args__ = (
        CheckConstraint(
            "(revoked_at IS NULL AND revoked_by IS NULL) OR "
            "(revoked_at IS NOT NULL AND revoked_by IS NOT NULL AND revoked_at >= assigned_at)",
            name="ck_user_sites_revocation",
        ),
        Index("ix_user_sites_site_id", "site_id"),
        Index(
            "uq_user_sites_current",
            "user_id",
            "site_id",
            unique=True,
            sqlite_where=text("revoked_at IS NULL"),
            postgresql_where=text("revoked_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", name="fk_user_sites_user_id_users", ondelete="RESTRICT"),
        nullable=False,
    )
    site_id: Mapped[int] = mapped_column(
        ForeignKey("sites.id", name="fk_user_sites_site_id_sites", ondelete="RESTRICT"),
        nullable=False,
    )
    assigned_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", name="fk_user_sites_assigned_by_users", ondelete="RESTRICT"),
        nullable=False,
    )
    assigned_at: Mapped[datetime] = mapped_column(TZDateTime, nullable=False, default=utcnow)
    revoked_at: Mapped[datetime | None] = mapped_column(TZDateTime, nullable=True)
    revoked_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", name="fk_user_sites_revoked_by_users", ondelete="RESTRICT"),
        nullable=True,
    )


class TrainingRecord(Base):
    __tablename__ = "training_records"
    __table_args__ = (
        CheckConstraint("expires_on > completed_on", name="ck_training_records_dates"),
        CheckConstraint(
            "supersedes_id IS NULL OR supersedes_id <> id",
            name="ck_training_records_not_self",
        ),
        Index(
            "ix_training_records_user_activity_expires",
            "user_id",
            "activity_code",
            "expires_on",
        ),
        Index(
            "uq_training_records_current",
            "user_id",
            "activity_code",
            unique=True,
            sqlite_where=text("superseded_at IS NULL"),
            postgresql_where=text("superseded_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", name="fk_training_records_user_id_users", ondelete="RESTRICT"),
        nullable=False,
    )
    activity_code: Mapped[str] = mapped_column(String(128), nullable=False)
    activity_name: Mapped[str] = mapped_column(String(255), nullable=False)
    completed_on: Mapped[date] = mapped_column(Date, nullable=False)
    expires_on: Mapped[date] = mapped_column(Date, nullable=False)
    recorded_by: Mapped[int] = mapped_column(
        ForeignKey(
            "users.id",
            name="fk_training_records_recorded_by_users",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    recorded_at: Mapped[datetime] = mapped_column(TZDateTime, nullable=False, default=utcnow)
    supersedes_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "training_records.id",
            name="fk_training_records_supersedes_id_training_records",
            ondelete="RESTRICT",
        ),
        nullable=True,
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    superseded_at: Mapped[datetime | None] = mapped_column(TZDateTime, nullable=True)


class FormDefinition(Base):
    __tablename__ = "form_definitions"
    __table_args__ = (
        UniqueConstraint("code", name="uq_form_definitions_code"),
        UniqueConstraint(
            "training_activity_code",
            name="uq_form_definitions_training_activity_code",
        ),
        CheckConstraint("cadence = 'daily'", name="ck_form_definitions_cadence"),
        CheckConstraint(
            "repeat_per IN ('site', 'equipment')",
            name="ck_form_definitions_repeat_per",
        ),
        CheckConstraint(_TRAINING_COLUMNS, name="ck_form_definitions_training"),
        CheckConstraint(
            "training_validity_days IS NULL OR training_validity_days > 0",
            name="ck_form_definitions_training_days",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    cadence: Mapped[str] = mapped_column(String(32), nullable=False)
    repeat_per: Mapped[str] = mapped_column(String(32), nullable=False)
    template_name: Mapped[str] = mapped_column(String(255), nullable=False)
    field_schema: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    validation_limits: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    training_activity_code: Mapped[str | None] = mapped_column(String(128), nullable=True)
    training_activity_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    training_validity_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    training_gated_action: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    created_at: Mapped[datetime] = mapped_column(TZDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(TZDateTime, nullable=False, default=utcnow)


class FormSubmission(Base):
    __tablename__ = "form_submissions"
    __table_args__ = (
        CheckConstraint(_SUBMISSION_STATE, name="ck_form_submissions_state"),
        CheckConstraint(_AMENDMENT_SHAPE, name="ck_form_submissions_amendment"),
        Index("ix_form_submissions_site_log_date", "site_id", "log_date"),
        Index(
            "uq_form_submissions_official_slot",
            "site_id",
            "form_definition_id",
            "log_date",
            "subject_key",
            unique=True,
            sqlite_where=text(
                "amends_submission_id IS NULL AND status IN ('submitted', 'archived')"
            ),
            postgresql_where=text(
                "amends_submission_id IS NULL AND status IN ('submitted', 'archived')"
            ),
        ),
        Index(
            "uq_form_submissions_draft_slot",
            "site_id",
            "form_definition_id",
            "log_date",
            "subject_key",
            unique=True,
            sqlite_where=text("amends_submission_id IS NULL AND status = 'draft'"),
            postgresql_where=text("amends_submission_id IS NULL AND status = 'draft'"),
        ),
        Index(
            "uq_form_submissions_draft_amendment",
            "amends_submission_id",
            unique=True,
            sqlite_where=text("status = 'draft' AND amends_submission_id IS NOT NULL"),
            postgresql_where=text("status = 'draft' AND amends_submission_id IS NOT NULL"),
        ),
        Index(
            "ix_form_submissions_pending_override",
            "site_id",
            sqlite_where=text(
                "has_pending_override = 1 AND status IN ('submitted', 'archived')"
            ),
            postgresql_where=text(
                "has_pending_override IS TRUE AND status IN ('submitted', 'archived')"
            ),
        ),
        Index(
            "ix_form_submissions_blocking_exception",
            "site_id",
            sqlite_where=text(
                "has_blocking_exception = 1 AND status IN ('submitted', 'archived')"
            ),
            postgresql_where=text(
                "has_blocking_exception IS TRUE AND status IN ('submitted', 'archived')"
            ),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    site_id: Mapped[int] = mapped_column(
        ForeignKey("sites.id", name="fk_form_submissions_site_id_sites", ondelete="RESTRICT"),
        nullable=False,
    )
    form_definition_id: Mapped[int] = mapped_column(
        ForeignKey(
            "form_definitions.id",
            name="fk_form_submissions_form_definition_id_form_definitions",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    definition_version: Mapped[int] = mapped_column(Integer, nullable=False)
    amends_submission_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "form_submissions.id",
            name="fk_form_submissions_amends_submission_id_form_submissions",
            ondelete="RESTRICT",
        ),
        nullable=True,
    )
    amendment_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    log_date: Mapped[date] = mapped_column(Date, nullable=False)
    subject_key: Mapped[str] = mapped_column(
        String(128), nullable=False, default="", server_default=text("''")
    )
    data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    validation_limits_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    validation_results: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    has_blocking_exception: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    has_pending_override: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    created_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", name="fk_form_submissions_created_by_users", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(TZDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(TZDateTime, nullable=False, default=utcnow)
    submitted_by: Mapped[int | None] = mapped_column(
        ForeignKey(
            "users.id",
            name="fk_form_submissions_submitted_by_users",
            ondelete="RESTRICT",
        ),
        nullable=True,
    )
    submitted_at: Mapped[datetime | None] = mapped_column(TZDateTime, nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(TZDateTime, nullable=True)


class Signature(Base):
    __tablename__ = "signatures"
    __table_args__ = (
        CheckConstraint("kind IN ('signature', 'initials')", name="ck_signatures_kind"),
        CheckConstraint(
            "replaces_signature_id IS NULL OR replaces_signature_id <> id",
            name="ck_signatures_not_self",
        ),
        Index("ix_signatures_submission_section", "form_submission_id", "section_key"),
        Index("ix_signatures_user_signed_at", "user_id", "signed_at"),
        Index(
            "uq_signatures_replaces",
            "replaces_signature_id",
            unique=True,
            sqlite_where=text("replaces_signature_id IS NOT NULL"),
            postgresql_where=text("replaces_signature_id IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    form_submission_id: Mapped[int] = mapped_column(
        ForeignKey(
            "form_submissions.id",
            name="fk_signatures_form_submission_id_form_submissions",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", name="fk_signatures_user_id_users", ondelete="RESTRICT"),
        nullable=False,
    )
    signer_display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    section_key: Mapped[str] = mapped_column(String(128), nullable=False)
    signed_at: Mapped[datetime] = mapped_column(TZDateTime, nullable=False)
    stroke_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    rendered_png: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    image_media_type: Mapped[str] = mapped_column(
        String(64), nullable=False, default="image/png", server_default=text("'image/png'")
    )
    training_record_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "training_records.id",
            name="fk_signatures_training_record_id_training_records",
            ondelete="RESTRICT",
        ),
        nullable=True,
    )
    authorization_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    replaces_signature_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "signatures.id",
            name="fk_signatures_replaces_signature_id_signatures",
            ondelete="RESTRICT",
        ),
        nullable=True,
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_site_occurred", "site_id", "occurred_at"),
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
        Index("ix_audit_logs_actor_occurred", "actor_user_id", "occurred_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(TZDateTime, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(TZDateTime, nullable=False)
    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", name="fk_audit_logs_actor_user_id_users", ondelete="RESTRICT"),
        nullable=True,
    )
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    site_id: Mapped[int | None] = mapped_column(
        ForeignKey("sites.id", name="fk_audit_logs_site_id_sites", ondelete="RESTRICT"),
        nullable=True,
    )
    details: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict, server_default=text("'{}'")
    )


class UserSession(Base):
    __tablename__ = "user_sessions"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_user_sessions_token_hash"),
        Index(
            "ix_user_sessions_active_user",
            "user_id",
            sqlite_where=text("revoked_at IS NULL"),
            postgresql_where=text("revoked_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", name="fk_user_sessions_user_id_users", ondelete="RESTRICT"),
        nullable=False,
    )
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(TZDateTime, nullable=False)
    last_activity_at: Mapped[datetime] = mapped_column(TZDateTime, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(TZDateTime, nullable=True)
