"""Phase 1 log forms shown in the app."""

from __future__ import annotations

FORM_CATALOG: tuple[dict[str, str], ...] = (
    {"id": "chlorine", "name": "Chlorine Log"},
    {"id": "machine_disinfection", "name": "Daily Machine Disinfection Log"},
    {"id": "cwp_water", "name": "CWP Daily Water Log"},
)


def get_available_forms() -> list[dict[str, str]]:
    """Return the log forms available in DLD."""
    return [dict(form) for form in FORM_CATALOG]
