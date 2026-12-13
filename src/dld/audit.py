"""Append-only audit log writes."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from dld.db import utcnow
from dld.models import AuditLog


def write_audit(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: str,
    actor_user_id: int | None = None,
    site_id: int | None = None,
    details: dict[str, Any] | None = None,
    occurred_at: datetime | None = None,
) -> AuditLog:
    now = utcnow()
    row = AuditLog(
        occurred_at=occurred_at or now,
        recorded_at=now,
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        site_id=site_id,
        details=details or {},
    )
    db.add(row)
    return row
