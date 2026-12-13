"""Backend copies of the database immutability rules.

The Alembic migration installs the same rules as triggers. These checks run
in the application so a mistake is caught even when a local database is
missing a trigger.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sqlalchemy import event, select, text

from dld.constants import STATUS_ARCHIVED, STATUS_DRAFT, STATUS_SUBMITTED
from dld.models import AuditLog, FormSubmission, Signature, TrainingRecord

_MUTABLE_OVERRIDE_KEYS = ("status", "reviewed_by", "reviewed_at")

_SUBMISSION_FIELDS = (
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
)

_ALWAYS_FROZEN = ("id", "site_id", "created_by", "created_at")

_FROZEN_AFTER_SUBMIT = (
    "form_definition_id",
    "definition_version",
    "amends_submission_id",
    "amendment_reason",
    "log_date",
    "subject_key",
    "data",
    "validation_limits_snapshot",
    "submitted_by",
    "submitted_at",
)

_TRAINING_FIELDS = (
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
)


class RecordImmutableError(RuntimeError):
    """A stored clinical record cannot be changed this way."""


def frozen_validation_results(document: Any) -> Any:
    """Drop the override fields a supervisor review is allowed to set."""
    if not isinstance(document, dict):
        return document
    frozen: dict[str, Any] = {}
    for key, field in document.items():
        if isinstance(field, dict) and isinstance(field.get("override"), dict):
            copied = dict(field)
            override = dict(copied["override"])
            for mutable_key in _MUTABLE_OVERRIDE_KEYS:
                override.pop(mutable_key, None)
            copied["override"] = override
            frozen[key] = copied
        else:
            frozen[key] = field
    return frozen


def validate_submission_change(before: Mapping[str, Any], after: Mapping[str, Any]) -> None:
    for field in _ALWAYS_FROZEN:
        if before[field] != after[field]:
            raise RecordImmutableError(f"{field} cannot change")

    old_status = before["status"]
    new_status = after["status"]

    if old_status == STATUS_DRAFT:
        if new_status == STATUS_ARCHIVED:
            raise RecordImmutableError(
                "draft submissions must be submitted before archive"
            )
        if new_status not in (STATUS_DRAFT, STATUS_SUBMITTED):
            raise RecordImmutableError("invalid status transition")
        return

    if old_status == STATUS_SUBMITTED and new_status == STATUS_DRAFT:
        raise RecordImmutableError("submitted submissions cannot return to draft")
    if old_status == STATUS_ARCHIVED and new_status != STATUS_ARCHIVED:
        raise RecordImmutableError("archived submissions cannot change status")
    if old_status == STATUS_SUBMITTED and new_status not in (
        STATUS_SUBMITTED,
        STATUS_ARCHIVED,
    ):
        raise RecordImmutableError("invalid status transition")

    for field in _FROZEN_AFTER_SUBMIT:
        if before[field] != after[field]:
            raise RecordImmutableError("submitted form data cannot change")

    archiving = old_status == STATUS_SUBMITTED and new_status == STATUS_ARCHIVED
    if archiving:
        if after["archived_at"] is None:
            raise RecordImmutableError("archiving sets archived_at")
        if (
            before["validation_results"] != after["validation_results"]
            or before["has_blocking_exception"] != after["has_blocking_exception"]
            or before["has_pending_override"] != after["has_pending_override"]
        ):
            raise RecordImmutableError("archiving may change only status and archived_at")
        return

    if new_status != old_status:
        raise RecordImmutableError("invalid status transition")
    if before["archived_at"] != after["archived_at"]:
        raise RecordImmutableError("archived_at cannot change on this update")
    if frozen_validation_results(before["validation_results"]) != frozen_validation_results(
        after["validation_results"]
    ):
        raise RecordImmutableError("override review cannot change the recorded reading")


def validate_training_change(before: Mapping[str, Any], after: Mapping[str, Any]) -> None:
    for field in _TRAINING_FIELDS:
        if field == "superseded_at":
            continue
        if before[field] != after[field]:
            raise RecordImmutableError("training records may only set superseded_at")
    if before["superseded_at"] is not None and before["superseded_at"] != after["superseded_at"]:
        raise RecordImmutableError("superseded_at cannot change once set")


def _persisted_values(connection, instance: object, fields: tuple[str, ...]) -> dict[str, Any]:
    """Read the stored row. Identity-map history is empty after expire."""
    table = instance.__table__
    row = connection.execute(select(table).where(table.c.id == instance.id)).mappings().one()
    return {field: row[field] for field in fields}


def _current_values(instance: object, fields: tuple[str, ...]) -> dict[str, Any]:
    return {field: getattr(instance, field) for field in fields}


def _guard_submission_update(mapper, connection, target: FormSubmission) -> None:
    before = _persisted_values(connection, target, _SUBMISSION_FIELDS)
    after = _current_values(target, _SUBMISSION_FIELDS)
    validate_submission_change(before, after)


def _guard_submission_delete(mapper, connection, target: FormSubmission) -> None:
    if target.status != STATUS_DRAFT:
        raise RecordImmutableError("only draft submissions can be deleted")
    found = connection.execute(
        text("SELECT 1 FROM signatures WHERE form_submission_id = :id LIMIT 1"),
        {"id": target.id},
    ).first()
    if found is not None:
        raise RecordImmutableError("a draft with signatures cannot be deleted")


def _guard_training_update(mapper, connection, target: TrainingRecord) -> None:
    before = _persisted_values(connection, target, _TRAINING_FIELDS)
    after = _current_values(target, _TRAINING_FIELDS)
    validate_training_change(before, after)


def _guard_training_delete(mapper, connection, target: TrainingRecord) -> None:
    raise RecordImmutableError("training records cannot be deleted")


def _guard_signature_update(mapper, connection, target: Signature) -> None:
    raise RecordImmutableError("signatures are immutable")


def _guard_signature_delete(mapper, connection, target: Signature) -> None:
    raise RecordImmutableError("signatures are immutable")


def _guard_audit_update(mapper, connection, target: AuditLog) -> None:
    raise RecordImmutableError("audit logs are immutable")


def _guard_audit_delete(mapper, connection, target: AuditLog) -> None:
    raise RecordImmutableError("audit logs are immutable")


_INSTALLED = False


def install_integrity_guards() -> None:
    global _INSTALLED
    if _INSTALLED:
        return
    event.listen(FormSubmission, "before_update", _guard_submission_update)
    event.listen(FormSubmission, "before_delete", _guard_submission_delete)
    event.listen(TrainingRecord, "before_update", _guard_training_update)
    event.listen(TrainingRecord, "before_delete", _guard_training_delete)
    event.listen(Signature, "before_update", _guard_signature_update)
    event.listen(Signature, "before_delete", _guard_signature_delete)
    event.listen(AuditLog, "before_update", _guard_audit_update)
    event.listen(AuditLog, "before_delete", _guard_audit_delete)
    _INSTALLED = True
