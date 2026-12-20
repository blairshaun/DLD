"""Activity-specific training checks.

A qualification is current from its completion date up to, and not including,
its expiration date. Machine disinfection has no activity code, so it never
asks for training.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from dld.models import FormDefinition, TrainingRecord


def current_qualification(
    db: Session,
    user_id: int,
    activity_code: str,
) -> TrainingRecord | None:
    """Return the qualification row that has not been superseded."""
    return db.scalar(
        select(TrainingRecord).where(
            TrainingRecord.user_id == user_id,
            TrainingRecord.activity_code == activity_code,
            TrainingRecord.superseded_at.is_(None),
        )
    )


def training_is_current(row: TrainingRecord | None, on_date: date) -> bool:
    if row is None:
        return False
    return row.completed_on <= on_date < row.expires_on


def training_block_message(
    db: Session,
    user_id: int,
    definition: FormDefinition,
    on_date: date,
) -> str | None:
    """Plain-language reason this person cannot fill in the log today.

    Returns None when the log has no training gate or the qualification is current.
    """
    code = definition.training_activity_code
    if not code:
        return None
    name = definition.training_activity_name or code
    row = current_qualification(db, user_id, code)
    if training_is_current(row, on_date):
        return None
    if row is None:
        return f"You need current {name} training before you can fill in this log."
    if on_date < row.completed_on:
        started = row.completed_on.strftime("%d %b %Y")
        return (
            f"Your {name} training starts on {started}. "
            "You cannot fill in this log yet."
        )
    expired = row.expires_on.strftime("%d %b %Y")
    return (
        f"Your {name} training expired on {expired}. "
        "You cannot fill in this log until it is renewed."
    )
