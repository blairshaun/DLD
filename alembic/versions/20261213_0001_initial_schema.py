"""Phase 1 tables, partial indexes, and immutability guards.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-13

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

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

_TABLES = (
    "user_sessions",
    "audit_logs",
    "signatures",
    "form_submissions",
    "form_definitions",
    "training_records",
    "user_sites",
    "users",
    "sites",
)

_TRIGGER_NAMES = (
    "form_submissions_guard_update",
    "form_submissions_guard_delete",
    "signatures_guard_update",
    "signatures_guard_delete",
    "audit_logs_guard_update",
    "audit_logs_guard_delete",
    "training_records_guard_update",
    "training_records_guard_delete",
)


def _fk(target: str, name: str) -> sa.ForeignKey:
    return sa.ForeignKey(target, name=name, ondelete="RESTRICT")


def _json_object_default():
    # PostgreSQL will not coerce a text default into json. SQLite will.
    if op.get_bind().dialect.name == "postgresql":
        return sa.literal_column("'{}'::json")
    return sa.text("'{}'")


def upgrade() -> None:
    _create_tables()
    _create_partial_indexes()
    dialect = op.get_bind().dialect.name
    if dialect == "sqlite":
        for statement in _SQLITE_GUARDS:
            op.execute(statement)
    elif dialect == "postgresql":
        for statement in _POSTGRES_GUARDS:
            op.execute(statement)
    else:
        raise RuntimeError(f"Unsupported database dialect: {dialect}")


def downgrade() -> None:
    dialect = op.get_bind().dialect.name
    if dialect == "sqlite":
        for name in _TRIGGER_NAMES:
            op.execute(f"DROP TRIGGER IF EXISTS {name}")
    elif dialect == "postgresql":
        for name, table in (
            ("form_submissions_guard_update", "form_submissions"),
            ("form_submissions_guard_delete", "form_submissions"),
            ("signatures_guard_update", "signatures"),
            ("signatures_guard_delete", "signatures"),
            ("audit_logs_guard_update", "audit_logs"),
            ("audit_logs_guard_delete", "audit_logs"),
            ("training_records_guard_update", "training_records"),
            ("training_records_guard_delete", "training_records"),
        ):
            op.execute(f"DROP TRIGGER IF EXISTS {name} ON {table}")
        for signature in (
            "dld_guard_form_submission_update()",
            "dld_guard_form_submission_delete()",
            "dld_guard_training_record_update()",
            "dld_reject_training_delete()",
            "dld_reject_mutation()",
            "dld_validation_results_frozen_equal(json, json)",
            "dld_frozen_validation_results(json)",
        ):
            op.execute(f"DROP FUNCTION IF EXISTS {signature}")
    for table in _TABLES:
        op.drop_table(table)


def _create_tables() -> None:
    op.create_table(
        "sites",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("active_from", sa.Date(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("config", sa.JSON(), nullable=False, server_default=_json_object_default()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("code", name="uq_sites_code"),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(length=128), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("failed_login_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("username", name="uq_users_username"),
        sa.CheckConstraint(
            "role IN ('technician', 'supervisor', 'administrator')",
            name="ck_users_role",
        ),
    )
    op.create_table(
        "user_sites",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), _fk("users.id", "fk_user_sites_user_id_users"), nullable=False),
        sa.Column("site_id", sa.Integer(), _fk("sites.id", "fk_user_sites_site_id_sites"), nullable=False),
        sa.Column(
            "assigned_by",
            sa.Integer(),
            _fk("users.id", "fk_user_sites_assigned_by_users"),
            nullable=False,
        ),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "revoked_by",
            sa.Integer(),
            _fk("users.id", "fk_user_sites_revoked_by_users"),
            nullable=True,
        ),
        sa.CheckConstraint(
            "(revoked_at IS NULL AND revoked_by IS NULL) OR "
            "(revoked_at IS NOT NULL AND revoked_by IS NOT NULL AND revoked_at >= assigned_at)",
            name="ck_user_sites_revocation",
        ),
        sa.Index("ix_user_sites_site_id", "site_id"),
    )
    op.create_table(
        "training_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            _fk("users.id", "fk_training_records_user_id_users"),
            nullable=False,
        ),
        sa.Column("activity_code", sa.String(length=128), nullable=False),
        sa.Column("activity_name", sa.String(length=255), nullable=False),
        sa.Column("completed_on", sa.Date(), nullable=False),
        sa.Column("expires_on", sa.Date(), nullable=False),
        sa.Column(
            "recorded_by",
            sa.Integer(),
            _fk("users.id", "fk_training_records_recorded_by_users"),
            nullable=False,
        ),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "supersedes_id",
            sa.Integer(),
            _fk("training_records.id", "fk_training_records_supersedes_id_training_records"),
            nullable=True,
        ),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("superseded_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("expires_on > completed_on", name="ck_training_records_dates"),
        sa.CheckConstraint(
            "supersedes_id IS NULL OR supersedes_id <> id",
            name="ck_training_records_not_self",
        ),
        sa.Index(
            "ix_training_records_user_activity_expires",
            "user_id",
            "activity_code",
            "expires_on",
        ),
    )
    op.create_table(
        "form_definitions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("cadence", sa.String(length=32), nullable=False),
        sa.Column("repeat_per", sa.String(length=32), nullable=False),
        sa.Column("template_name", sa.String(length=255), nullable=False),
        sa.Column("field_schema", sa.JSON(), nullable=False),
        sa.Column("validation_limits", sa.JSON(), nullable=False),
        sa.Column("training_activity_code", sa.String(length=128), nullable=True),
        sa.Column("training_activity_name", sa.String(length=255), nullable=True),
        sa.Column("training_validity_days", sa.Integer(), nullable=True),
        sa.Column("training_gated_action", sa.String(length=64), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("code", name="uq_form_definitions_code"),
        sa.UniqueConstraint(
            "training_activity_code",
            name="uq_form_definitions_training_activity_code",
        ),
        sa.CheckConstraint("cadence = 'daily'", name="ck_form_definitions_cadence"),
        sa.CheckConstraint(
            "repeat_per IN ('site', 'equipment')",
            name="ck_form_definitions_repeat_per",
        ),
        sa.CheckConstraint(_TRAINING_COLUMNS, name="ck_form_definitions_training"),
        sa.CheckConstraint(
            "training_validity_days IS NULL OR training_validity_days > 0",
            name="ck_form_definitions_training_days",
        ),
    )
    op.create_table(
        "form_submissions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "site_id",
            sa.Integer(),
            _fk("sites.id", "fk_form_submissions_site_id_sites"),
            nullable=False,
        ),
        sa.Column(
            "form_definition_id",
            sa.Integer(),
            _fk("form_definitions.id", "fk_form_submissions_form_definition_id_form_definitions"),
            nullable=False,
        ),
        sa.Column("definition_version", sa.Integer(), nullable=False),
        sa.Column(
            "amends_submission_id",
            sa.Integer(),
            _fk("form_submissions.id", "fk_form_submissions_amends_submission_id_form_submissions"),
            nullable=True,
        ),
        sa.Column("amendment_reason", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("log_date", sa.Date(), nullable=False),
        sa.Column(
            "subject_key",
            sa.String(length=128),
            nullable=False,
            server_default=sa.text("''"),
        ),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("validation_limits_snapshot", sa.JSON(), nullable=True),
        sa.Column("validation_results", sa.JSON(), nullable=True),
        sa.Column(
            "has_blocking_exception",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "has_pending_override",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "created_by",
            sa.Integer(),
            _fk("users.id", "fk_form_submissions_created_by_users"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "submitted_by",
            sa.Integer(),
            _fk("users.id", "fk_form_submissions_submitted_by_users"),
            nullable=True,
        ),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(_SUBMISSION_STATE, name="ck_form_submissions_state"),
        sa.CheckConstraint(_AMENDMENT_SHAPE, name="ck_form_submissions_amendment"),
        sa.Index("ix_form_submissions_site_log_date", "site_id", "log_date"),
    )
    op.create_table(
        "signatures",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "form_submission_id",
            sa.Integer(),
            _fk("form_submissions.id", "fk_signatures_form_submission_id_form_submissions"),
            nullable=False,
        ),
        sa.Column("user_id", sa.Integer(), _fk("users.id", "fk_signatures_user_id_users"), nullable=False),
        sa.Column("signer_display_name", sa.String(length=255), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("section_key", sa.String(length=128), nullable=False),
        sa.Column("signed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("stroke_data", sa.JSON(), nullable=False),
        sa.Column("rendered_png", sa.LargeBinary(), nullable=False),
        sa.Column(
            "image_media_type",
            sa.String(length=64),
            nullable=False,
            server_default=sa.text("'image/png'"),
        ),
        sa.Column(
            "training_record_id",
            sa.Integer(),
            _fk("training_records.id", "fk_signatures_training_record_id_training_records"),
            nullable=True,
        ),
        sa.Column("authorization_snapshot", sa.JSON(), nullable=False),
        sa.Column(
            "replaces_signature_id",
            sa.Integer(),
            _fk("signatures.id", "fk_signatures_replaces_signature_id_signatures"),
            nullable=True,
        ),
        sa.CheckConstraint("kind IN ('signature', 'initials')", name="ck_signatures_kind"),
        sa.CheckConstraint(
            "replaces_signature_id IS NULL OR replaces_signature_id <> id",
            name="ck_signatures_not_self",
        ),
        sa.Index("ix_signatures_submission_section", "form_submission_id", "section_key"),
        sa.Index("ix_signatures_user_signed_at", "user_id", "signed_at"),
    )
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "actor_user_id",
            sa.Integer(),
            _fk("users.id", "fk_audit_logs_actor_user_id_users"),
            nullable=True,
        ),
        sa.Column("action", sa.String(length=128), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=False),
        sa.Column(
            "site_id",
            sa.Integer(),
            _fk("sites.id", "fk_audit_logs_site_id_sites"),
            nullable=True,
        ),
        sa.Column("details", sa.JSON(), nullable=False, server_default=_json_object_default()),
        sa.Index("ix_audit_logs_site_occurred", "site_id", "occurred_at"),
        sa.Index("ix_audit_logs_entity", "entity_type", "entity_id"),
        sa.Index("ix_audit_logs_actor_occurred", "actor_user_id", "occurred_at"),
    )
    op.create_table(
        "user_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            _fk("users.id", "fk_user_sessions_user_id_users"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("token_hash", name="uq_user_sessions_token_hash"),
    )


def _partial_index(name: str, table: str, columns: list[str], where: str, *, unique: bool) -> None:
    op.create_index(
        name,
        table,
        columns,
        unique=unique,
        sqlite_where=sa.text(where),
        postgresql_where=sa.text(where),
    )


def _create_partial_indexes() -> None:
    _partial_index(
        "uq_user_sites_current",
        "user_sites",
        ["user_id", "site_id"],
        "revoked_at IS NULL",
        unique=True,
    )
    _partial_index(
        "uq_training_records_current",
        "training_records",
        ["user_id", "activity_code"],
        "superseded_at IS NULL",
        unique=True,
    )
    _partial_index(
        "uq_form_submissions_official_slot",
        "form_submissions",
        ["site_id", "form_definition_id", "log_date", "subject_key"],
        "amends_submission_id IS NULL AND status IN ('submitted', 'archived')",
        unique=True,
    )
    _partial_index(
        "uq_form_submissions_draft_slot",
        "form_submissions",
        ["site_id", "form_definition_id", "log_date", "subject_key"],
        "amends_submission_id IS NULL AND status = 'draft'",
        unique=True,
    )
    _partial_index(
        "uq_form_submissions_draft_amendment",
        "form_submissions",
        ["amends_submission_id"],
        "status = 'draft' AND amends_submission_id IS NOT NULL",
        unique=True,
    )
    _partial_index(
        "uq_signatures_replaces",
        "signatures",
        ["replaces_signature_id"],
        "replaces_signature_id IS NOT NULL",
        unique=True,
    )
    _partial_index(
        "ix_user_sessions_active_user",
        "user_sessions",
        ["user_id"],
        "revoked_at IS NULL",
        unique=False,
    )
    op.create_index(
        "ix_form_submissions_pending_override",
        "form_submissions",
        ["site_id"],
        sqlite_where=sa.text(
            "has_pending_override = 1 AND status IN ('submitted', 'archived')"
        ),
        postgresql_where=sa.text(
            "has_pending_override IS TRUE AND status IN ('submitted', 'archived')"
        ),
    )
    op.create_index(
        "ix_form_submissions_blocking_exception",
        "form_submissions",
        ["site_id"],
        sqlite_where=sa.text(
            "has_blocking_exception = 1 AND status IN ('submitted', 'archived')"
        ),
        postgresql_where=sa.text(
            "has_blocking_exception IS TRUE AND status IN ('submitted', 'archived')"
        ),
    )


_SQLITE_GUARDS = (
    """
    CREATE TRIGGER form_submissions_guard_update
    BEFORE UPDATE ON form_submissions
    FOR EACH ROW
    BEGIN
        SELECT RAISE(ABORT, 'id cannot change')
        WHERE NEW.id IS NOT OLD.id;

        SELECT RAISE(ABORT, 'site_id cannot change')
        WHERE NEW.site_id IS NOT OLD.site_id;

        SELECT RAISE(ABORT, 'created_by cannot change')
        WHERE NEW.created_by IS NOT OLD.created_by;

        SELECT RAISE(ABORT, 'created_at cannot change')
        WHERE NEW.created_at IS NOT OLD.created_at;

        SELECT RAISE(ABORT, 'draft submissions must be submitted before archive')
        WHERE OLD.status = 'draft' AND NEW.status = 'archived';

        SELECT RAISE(ABORT, 'submitted submissions cannot return to draft')
        WHERE OLD.status = 'submitted' AND NEW.status = 'draft';

        SELECT RAISE(ABORT, 'archived submissions cannot change status')
        WHERE OLD.status = 'archived' AND NEW.status != 'archived';

        SELECT RAISE(ABORT, 'submitted form data cannot change')
        WHERE OLD.status IN ('submitted', 'archived') AND (
            NEW.form_definition_id IS NOT OLD.form_definition_id
            OR NEW.definition_version IS NOT OLD.definition_version
            OR NEW.amends_submission_id IS NOT OLD.amends_submission_id
            OR NEW.amendment_reason IS NOT OLD.amendment_reason
            OR NEW.log_date IS NOT OLD.log_date
            OR NEW.subject_key IS NOT OLD.subject_key
            OR NEW.data IS NOT OLD.data
            OR NEW.validation_limits_snapshot IS NOT OLD.validation_limits_snapshot
            OR NEW.submitted_by IS NOT OLD.submitted_by
            OR NEW.submitted_at IS NOT OLD.submitted_at
        );

        SELECT RAISE(ABORT, 'archiving may change only status and archived_at')
        WHERE OLD.status = 'submitted' AND NEW.status = 'archived' AND (
            NEW.archived_at IS NULL
            OR NEW.validation_results IS NOT OLD.validation_results
            OR NEW.has_blocking_exception IS NOT OLD.has_blocking_exception
            OR NEW.has_pending_override IS NOT OLD.has_pending_override
        );

        SELECT RAISE(ABORT, 'override review cannot change the recorded reading')
        WHERE OLD.status IN ('submitted', 'archived')
          AND NEW.status = OLD.status
          AND (
            (OLD.validation_results IS NULL) != (NEW.validation_results IS NULL)
            OR EXISTS (
                SELECT 1 FROM json_each(OLD.validation_results) AS old_field
                WHERE NOT EXISTS (
                    SELECT 1 FROM json_each(NEW.validation_results) AS new_field
                    WHERE new_field.key = old_field.key
                )
            )
            OR EXISTS (
                SELECT 1 FROM json_each(NEW.validation_results) AS new_field
                WHERE NOT EXISTS (
                    SELECT 1 FROM json_each(OLD.validation_results) AS old_field
                    WHERE old_field.key = new_field.key
                )
            )
            OR EXISTS (
                SELECT 1
                FROM json_each(OLD.validation_results) AS old_field
                JOIN json_each(NEW.validation_results) AS new_field
                  ON new_field.key = old_field.key
                WHERE json_remove(
                    old_field.value,
                    '$.override.status',
                    '$.override.reviewed_by',
                    '$.override.reviewed_at'
                ) != json_remove(
                    new_field.value,
                    '$.override.status',
                    '$.override.reviewed_by',
                    '$.override.reviewed_at'
                )
            )
          );

        SELECT RAISE(ABORT, 'archived_at cannot change on this update')
        WHERE OLD.status IN ('submitted', 'archived')
          AND NEW.status = OLD.status
          AND NEW.archived_at IS NOT OLD.archived_at;
    END
    """,
    """
    CREATE TRIGGER form_submissions_guard_delete
    BEFORE DELETE ON form_submissions
    FOR EACH ROW
    BEGIN
        SELECT RAISE(ABORT, 'only draft submissions can be deleted')
        WHERE OLD.status != 'draft';

        SELECT RAISE(ABORT, 'a draft with signatures cannot be deleted')
        WHERE OLD.status = 'draft' AND EXISTS (
            SELECT 1 FROM signatures WHERE form_submission_id = OLD.id
        );
    END
    """,
    """
    CREATE TRIGGER signatures_guard_update
    BEFORE UPDATE ON signatures
    FOR EACH ROW
    BEGIN
        SELECT RAISE(ABORT, 'signatures are immutable');
    END
    """,
    """
    CREATE TRIGGER signatures_guard_delete
    BEFORE DELETE ON signatures
    FOR EACH ROW
    BEGIN
        SELECT RAISE(ABORT, 'signatures are immutable');
    END
    """,
    """
    CREATE TRIGGER audit_logs_guard_update
    BEFORE UPDATE ON audit_logs
    FOR EACH ROW
    BEGIN
        SELECT RAISE(ABORT, 'audit logs are immutable');
    END
    """,
    """
    CREATE TRIGGER audit_logs_guard_delete
    BEFORE DELETE ON audit_logs
    FOR EACH ROW
    BEGIN
        SELECT RAISE(ABORT, 'audit logs are immutable');
    END
    """,
    """
    CREATE TRIGGER training_records_guard_update
    BEFORE UPDATE ON training_records
    FOR EACH ROW
    BEGIN
        SELECT RAISE(ABORT, 'training records may only set superseded_at')
        WHERE NEW.user_id IS NOT OLD.user_id
           OR NEW.activity_code IS NOT OLD.activity_code
           OR NEW.activity_name IS NOT OLD.activity_name
           OR NEW.completed_on IS NOT OLD.completed_on
           OR NEW.expires_on IS NOT OLD.expires_on
           OR NEW.recorded_by IS NOT OLD.recorded_by
           OR NEW.recorded_at IS NOT OLD.recorded_at
           OR NEW.supersedes_id IS NOT OLD.supersedes_id
           OR NEW.note IS NOT OLD.note;

        SELECT RAISE(ABORT, 'superseded_at cannot change once set')
        WHERE OLD.superseded_at IS NOT NULL
          AND NEW.superseded_at IS NOT OLD.superseded_at;
    END
    """,
    """
    CREATE TRIGGER training_records_guard_delete
    BEFORE DELETE ON training_records
    FOR EACH ROW
    BEGIN
        SELECT RAISE(ABORT, 'training records cannot be deleted');
    END
    """,
)

_POSTGRES_GUARDS = (
    """
    CREATE OR REPLACE FUNCTION dld_frozen_validation_results(doc json)
    RETURNS jsonb
    LANGUAGE plpgsql
    IMMUTABLE
    AS $$
    DECLARE
        result jsonb := CAST('{}' AS jsonb);
        field_key text;
        field_value jsonb;
        frozen_override jsonb;
    BEGIN
        IF doc IS NULL THEN
            RETURN NULL;
        END IF;
        IF jsonb_typeof(CAST(doc AS jsonb)) <> 'object' THEN
            RETURN CAST(doc AS jsonb);
        END IF;
        FOR field_key IN SELECT jsonb_object_keys(CAST(doc AS jsonb))
        LOOP
            field_value := CAST(doc AS jsonb) -> field_key;
            IF jsonb_typeof(field_value) = 'object'
               AND jsonb_exists(field_value, 'override')
               AND jsonb_typeof(field_value -> 'override') = 'object' THEN
                frozen_override := (field_value -> 'override')
                    - 'status' - 'reviewed_by' - 'reviewed_at';
                field_value := jsonb_set(field_value, '{override}', frozen_override, true);
            END IF;
            result := result || jsonb_build_object(field_key, field_value);
        END LOOP;
        RETURN result;
    END;
    $$
    """,
    """
    CREATE OR REPLACE FUNCTION dld_validation_results_frozen_equal(old_doc json, new_doc json)
    RETURNS boolean
    LANGUAGE plpgsql
    IMMUTABLE
    AS $$
    BEGIN
        IF old_doc IS NULL AND new_doc IS NULL THEN
            RETURN true;
        END IF;
        IF old_doc IS NULL OR new_doc IS NULL THEN
            RETURN false;
        END IF;
        RETURN dld_frozen_validation_results(old_doc) = dld_frozen_validation_results(new_doc);
    END;
    $$
    """,
    """
    CREATE OR REPLACE FUNCTION dld_guard_form_submission_update()
    RETURNS trigger
    LANGUAGE plpgsql
    AS $$
    BEGIN
        IF NEW.id IS DISTINCT FROM OLD.id THEN
            RAISE EXCEPTION 'id cannot change';
        END IF;
        IF NEW.site_id IS DISTINCT FROM OLD.site_id THEN
            RAISE EXCEPTION 'site_id cannot change';
        END IF;
        IF NEW.created_by IS DISTINCT FROM OLD.created_by THEN
            RAISE EXCEPTION 'created_by cannot change';
        END IF;
        IF NEW.created_at IS DISTINCT FROM OLD.created_at THEN
            RAISE EXCEPTION 'created_at cannot change';
        END IF;
        IF OLD.status = 'draft' AND NEW.status = 'archived' THEN
            RAISE EXCEPTION 'draft submissions must be submitted before archive';
        END IF;
        IF OLD.status = 'submitted' AND NEW.status = 'draft' THEN
            RAISE EXCEPTION 'submitted submissions cannot return to draft';
        END IF;
        IF OLD.status = 'archived' AND NEW.status <> 'archived' THEN
            RAISE EXCEPTION 'archived submissions cannot change status';
        END IF;
        IF OLD.status IN ('submitted', 'archived') THEN
            IF NEW.form_definition_id IS DISTINCT FROM OLD.form_definition_id
               OR NEW.definition_version IS DISTINCT FROM OLD.definition_version
               OR NEW.amends_submission_id IS DISTINCT FROM OLD.amends_submission_id
               OR NEW.amendment_reason IS DISTINCT FROM OLD.amendment_reason
               OR NEW.log_date IS DISTINCT FROM OLD.log_date
               OR NEW.subject_key IS DISTINCT FROM OLD.subject_key
               OR CAST(NEW.data AS jsonb) IS DISTINCT FROM CAST(OLD.data AS jsonb)
               OR CAST(NEW.validation_limits_snapshot AS jsonb)
                  IS DISTINCT FROM CAST(OLD.validation_limits_snapshot AS jsonb)
               OR NEW.submitted_by IS DISTINCT FROM OLD.submitted_by
               OR NEW.submitted_at IS DISTINCT FROM OLD.submitted_at
            THEN
                RAISE EXCEPTION 'submitted form data cannot change';
            END IF;
        END IF;
        IF OLD.status = 'submitted' AND NEW.status = 'archived' THEN
            IF NEW.archived_at IS NULL
               OR CAST(NEW.validation_results AS jsonb)
                  IS DISTINCT FROM CAST(OLD.validation_results AS jsonb)
               OR NEW.has_blocking_exception IS DISTINCT FROM OLD.has_blocking_exception
               OR NEW.has_pending_override IS DISTINCT FROM OLD.has_pending_override
            THEN
                RAISE EXCEPTION 'archiving may change only status and archived_at';
            END IF;
            RETURN NEW;
        END IF;
        IF OLD.status IN ('submitted', 'archived') AND NEW.status = OLD.status THEN
            IF NOT dld_validation_results_frozen_equal(
                OLD.validation_results, NEW.validation_results
            ) THEN
                RAISE EXCEPTION 'override review cannot change the recorded reading';
            END IF;
            IF NEW.archived_at IS DISTINCT FROM OLD.archived_at THEN
                RAISE EXCEPTION 'archived_at cannot change on this update';
            END IF;
        END IF;
        RETURN NEW;
    END;
    $$
    """,
    """
    CREATE OR REPLACE FUNCTION dld_guard_form_submission_delete()
    RETURNS trigger
    LANGUAGE plpgsql
    AS $$
    BEGIN
        IF OLD.status <> 'draft' THEN
            RAISE EXCEPTION 'only draft submissions can be deleted';
        END IF;
        IF EXISTS (SELECT 1 FROM signatures WHERE form_submission_id = OLD.id) THEN
            RAISE EXCEPTION 'a draft with signatures cannot be deleted';
        END IF;
        RETURN OLD;
    END;
    $$
    """,
    """
    CREATE OR REPLACE FUNCTION dld_guard_training_record_update()
    RETURNS trigger
    LANGUAGE plpgsql
    AS $$
    BEGIN
        IF NEW.user_id IS DISTINCT FROM OLD.user_id
           OR NEW.activity_code IS DISTINCT FROM OLD.activity_code
           OR NEW.activity_name IS DISTINCT FROM OLD.activity_name
           OR NEW.completed_on IS DISTINCT FROM OLD.completed_on
           OR NEW.expires_on IS DISTINCT FROM OLD.expires_on
           OR NEW.recorded_by IS DISTINCT FROM OLD.recorded_by
           OR NEW.recorded_at IS DISTINCT FROM OLD.recorded_at
           OR NEW.supersedes_id IS DISTINCT FROM OLD.supersedes_id
           OR NEW.note IS DISTINCT FROM OLD.note
        THEN
            RAISE EXCEPTION 'training records may only set superseded_at';
        END IF;
        IF OLD.superseded_at IS NOT NULL
           AND NEW.superseded_at IS DISTINCT FROM OLD.superseded_at THEN
            RAISE EXCEPTION 'superseded_at cannot change once set';
        END IF;
        RETURN NEW;
    END;
    $$
    """,
    """
    CREATE OR REPLACE FUNCTION dld_reject_training_delete()
    RETURNS trigger
    LANGUAGE plpgsql
    AS $$
    BEGIN
        RAISE EXCEPTION 'training records cannot be deleted';
    END;
    $$
    """,
    """
    CREATE OR REPLACE FUNCTION dld_reject_mutation()
    RETURNS trigger
    LANGUAGE plpgsql
    AS $$
    BEGIN
        IF TG_TABLE_NAME = 'signatures' THEN
            RAISE EXCEPTION 'signatures are immutable';
        END IF;
        IF TG_TABLE_NAME = 'audit_logs' THEN
            RAISE EXCEPTION 'audit logs are immutable';
        END IF;
        RAISE EXCEPTION 'this record cannot be changed';
    END;
    $$
    """,
    """
    CREATE TRIGGER form_submissions_guard_update
    BEFORE UPDATE ON form_submissions
    FOR EACH ROW
    EXECUTE PROCEDURE dld_guard_form_submission_update()
    """,
    """
    CREATE TRIGGER form_submissions_guard_delete
    BEFORE DELETE ON form_submissions
    FOR EACH ROW
    EXECUTE PROCEDURE dld_guard_form_submission_delete()
    """,
    """
    CREATE TRIGGER signatures_guard_update
    BEFORE UPDATE ON signatures
    FOR EACH ROW
    EXECUTE PROCEDURE dld_reject_mutation()
    """,
    """
    CREATE TRIGGER signatures_guard_delete
    BEFORE DELETE ON signatures
    FOR EACH ROW
    EXECUTE PROCEDURE dld_reject_mutation()
    """,
    """
    CREATE TRIGGER audit_logs_guard_update
    BEFORE UPDATE ON audit_logs
    FOR EACH ROW
    EXECUTE PROCEDURE dld_reject_mutation()
    """,
    """
    CREATE TRIGGER audit_logs_guard_delete
    BEFORE DELETE ON audit_logs
    FOR EACH ROW
    EXECUTE PROCEDURE dld_reject_mutation()
    """,
    """
    CREATE TRIGGER training_records_guard_update
    BEFORE UPDATE ON training_records
    FOR EACH ROW
    EXECUTE PROCEDURE dld_guard_training_record_update()
    """,
    """
    CREATE TRIGGER training_records_guard_delete
    BEFORE DELETE ON training_records
    FOR EACH ROW
    EXECUTE PROCEDURE dld_reject_training_delete()
    """,
)
