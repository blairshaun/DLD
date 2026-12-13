"""Clinic-local dates. Event timestamps stay in UTC."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def local_today(timezone_name: str) -> date:
    """Return today's calendar date in an IANA timezone such as America/Chicago."""
    try:
        zone = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Unknown timezone: {timezone_name}") from exc
    return datetime.now(zone).date()
