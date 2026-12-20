"""Layout-independent form checks.

Field lists and acceptable ranges live on the form definition (JSON).
This module does not know which paper log it is rendering.
A new paper log is a new definition, not a new Python page.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from dld.constants import (
    OVERRIDE_APPROVED,
    OVERRIDE_PENDING,
    OVERRIDE_REJECTED,
)

_KEY = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_DATA_TYPES = frozenset({"text", "number", "integer", "date", "choice"})
_NUMERIC = frozenset({"number", "integer"})
_TEXT_MAX = 2000
_REASON_MAX = 1000
_MAX_ABS = Decimal("1000000000")

_REVIEW_NOTES = {
    OVERRIDE_PENDING: "Waiting for a supervisor to review this reading.",
    OVERRIDE_APPROVED: "A supervisor approved this out-of-range reading.",
    OVERRIDE_REJECTED: "A supervisor rejected this out-of-range reading.",
}


class SchemaError(ValueError):
    """The form definition JSON cannot be used."""


@dataclass(frozen=True)
class SectionSpec:
    key: str
    label: str
    requires_signature: bool
    help: str | None = None


@dataclass(frozen=True)
class FieldSpec:
    key: str
    label: str
    section_key: str
    data_type: str
    required: bool
    unit: str | None = None
    help: str | None = None
    multiline: bool = False
    options: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class FormSchema:
    sections: tuple[SectionSpec, ...]
    fields: tuple[FieldSpec, ...]
    also_known_as: str | None = None

    def field(self, key: str) -> FieldSpec | None:
        for item in self.fields:
            if item.key == key:
                return item
        return None


@dataclass
class FieldOutcome:
    key: str
    entered: str
    stored: Any = None
    error: str | None = None
    warning: str | None = None
    range_text: str | None = None
    in_range: bool | None = None
    out_of_range: bool = False
    reason: str = ""


@dataclass
class Judgment:
    data: dict[str, Any]
    validation_results: dict[str, Any]
    outcomes: dict[str, FieldOutcome]
    can_submit: bool
    has_blocking_exception: bool
    has_pending_override: bool
    summary_error: str | None = None


@dataclass
class FieldView:
    key: str
    label: str
    section_key: str
    data_type: str
    required: bool
    unit: str | None
    help: str | None
    multiline: bool
    options: tuple[tuple[str, str], ...]
    value: str
    display: str
    range_text: str | None
    error: str | None
    warning: str | None
    out_of_range: bool
    reason: str
    reason_hint: str
    review_note: str


@dataclass
class SectionGroup:
    section: SectionSpec
    fields: list[FieldView] = field(default_factory=list)


def parse_schema(document: Any) -> FormSchema:
    """Turn a field_schema object into sections and fields."""
    if not isinstance(document, dict):
        raise SchemaError("Form template must be a JSON object.")
    alias = document.get("also_known_as")
    if alias is not None and not isinstance(alias, str):
        raise SchemaError("also_known_as must be text.")
    alias = alias.strip() if isinstance(alias, str) and alias.strip() else None

    raw_sections = document.get("sections", [])
    raw_fields = document.get("fields", [])
    if not isinstance(raw_sections, list) or not isinstance(raw_fields, list):
        raise SchemaError("sections and fields must be lists.")

    sections: list[SectionSpec] = []
    seen_sections: set[str] = set()
    for item in raw_sections:
        if not isinstance(item, dict):
            raise SchemaError("Each section must be an object.")
        key = _require_key(item.get("key"), "section")
        if key in seen_sections:
            raise SchemaError(f"Duplicate section {key}.")
        seen_sections.add(key)
        label = _require_label(item.get("label"), key)
        requires = item.get("requires_signature", False)
        if not isinstance(requires, bool):
            raise SchemaError(f"Section {key} has a bad requires_signature flag.")
        sections.append(
            SectionSpec(
                key=key,
                label=label,
                requires_signature=requires,
                help=_optional_text(item.get("help")),
            )
        )

    fields: list[FieldSpec] = []
    seen_fields: set[str] = set()
    for item in raw_fields:
        if not isinstance(item, dict):
            raise SchemaError("Each field must be an object.")
        key = _require_key(item.get("key"), "field")
        if key in seen_fields:
            raise SchemaError(f"Duplicate field {key}.")
        seen_fields.add(key)
        data_type = item.get("data_type")
        if data_type not in _DATA_TYPES:
            raise SchemaError(f"Field {key} has an unknown data type.")
        required = item.get("required")
        if not isinstance(required, bool):
            raise SchemaError(f"Field {key} must say whether it is required.")
        section_key = _require_key(item.get("section_key"), "section")
        multiline = item.get("multiline", False)
        if not isinstance(multiline, bool):
            raise SchemaError(f"Field {key} has a bad multiline flag.")
        if multiline and data_type != "text":
            raise SchemaError(f"Only text fields can be multiline ({key}).")
        options = _parse_options(key, data_type, item.get("options"))
        fields.append(
            FieldSpec(
                key=key,
                label=_require_label(item.get("label"), key),
                section_key=section_key,
                data_type=data_type,
                required=required,
                unit=_optional_text(item.get("unit")),
                help=_optional_text(item.get("help")),
                multiline=multiline,
                options=options,
            )
        )
    return FormSchema(sections=tuple(sections), fields=tuple(fields), also_known_as=alias)


def validate_template(schema_document: Any, limits: Any) -> FormSchema:
    """Check a template file before it is stored."""
    schema = parse_schema(schema_document)
    if not isinstance(limits, dict):
        raise SchemaError("validation_limits must be an object.")
    numeric = {item.key for item in schema.fields if item.data_type in _NUMERIC}
    for key, spec in limits.items():
        if key not in numeric:
            raise SchemaError(f"Limits for {key} need a number field.")
        _limit_spec(key, spec)
    return schema


def judge(
    schema: FormSchema,
    limits: dict[str, Any] | None,
    values: dict[str, str],
    reasons: dict[str, str],
    *,
    finalize: bool,
    approve_overrides: bool,
    actor_user_id: int,
    now: datetime,
) -> Judgment:
    """Check posted strings against the definition.

    Out-of-range numbers are kept and flagged. They are not silently accepted.
    A non-empty reason is required before submit. When finalize is set and
    approve_overrides is true, that reason is stored as an approved review.
    """
    limit_map = limits or {}
    outcomes: dict[str, FieldOutcome] = {}
    data: dict[str, Any] = {}
    results: dict[str, Any] = {}

    for spec in schema.fields:
        outcome = _judge_field(spec, limit_map.get(spec.key), values.get(spec.key, ""))
        typed_reason = str(reasons.get(spec.key, "")).strip()
        if outcome.out_of_range:
            if len(typed_reason) > _REASON_MAX:
                outcome.error = f"Use {_REASON_MAX} characters or fewer for the review reason."
                outcome.reason = typed_reason
            else:
                outcome.reason = typed_reason
        outcomes[spec.key] = outcome
        if outcome.stored is not None and _keep_stored(spec, outcome):
            data[spec.key] = outcome.stored
        result = _result_row(
            spec,
            outcome,
            finalize=finalize,
            approve_overrides=approve_overrides,
            actor_user_id=actor_user_id,
            now=now,
        )
        if result is not None:
            results[spec.key] = result

    blocking, pending = _flags(results)
    blocked = any(item.error or (item.out_of_range and not _usable_reason(item)) for item in outcomes.values())
    summary = None
    if not schema.fields:
        summary = "This log has no fields yet, so it cannot be submitted."
        blocked = True
    return Judgment(
        data=data,
        validation_results=results,
        outcomes=outcomes,
        can_submit=not blocked and summary is None,
        has_blocking_exception=blocking,
        has_pending_override=pending,
        summary_error=summary,
    )


def describe_limits(limits: dict[str, Any] | None, unit: str | None) -> str:
    """Short sentence for the acceptable range. Empty when there is no range."""
    if not isinstance(limits, dict):
        return ""
    try:
        low = _bound(limits, "min")
        high = _bound(limits, "max")
    except SchemaError:
        return ""
    if low is None and high is None:
        return ""
    low_in = _inclusive(limits, "min_inclusive")
    high_in = _inclusive(limits, "max_inclusive")
    unit_text = f" {unit}" if unit else ""
    if low is not None and high is not None and low_in and not high_in and low == 0:
        return f"Acceptable: below {_num(high)}{unit_text}."
    if low is None and high is not None and not high_in:
        return f"Acceptable: below {_num(high)}{unit_text}."
    if low is None and high is not None and high_in:
        return f"Acceptable: {_num(high)}{unit_text} or below."
    if high is None and low is not None and low_in:
        return f"Acceptable: {_num(low)}{unit_text} or above."
    if high is None and low is not None and not low_in:
        return f"Acceptable: above {_num(low)}{unit_text}."
    if low is not None and high is not None and low_in and high_in:
        return f"Acceptable: {_num(low)} to {_num(high)}{unit_text}."
    return f"Acceptable: {_num(low)} to {_num(high)}{unit_text}."


def views_for_draft(
    schema: FormSchema,
    judgment: Judgment,
    *,
    approve_overrides: bool,
) -> list[FieldView]:
    views: list[FieldView] = []
    for spec in schema.fields:
        outcome = judgment.outcomes[spec.key]
        if outcome.out_of_range and outcome.reason and not outcome.error:
            if approve_overrides:
                hint = "This reason approves the reading when you submit."
            else:
                hint = "This reason is sent for review when you submit."
        elif outcome.out_of_range:
            hint = "Add a reason to send this for review, or change the number."
        else:
            hint = ""
        views.append(_view_from_spec(spec, outcome, reason_hint=hint, review_note=""))
    return views


def views_for_record(
    schema: FormSchema,
    data: dict[str, Any] | None,
    results: dict[str, Any] | None,
    limits: dict[str, Any] | None,
) -> list[FieldView]:
    """Read-only fields from a stored log. Uses the saved judgment, not live limits."""
    stored = data or {}
    judged = results or {}
    limit_map = limits or {}
    views: list[FieldView] = []
    known: set[str] = set()
    for spec in schema.fields:
        known.add(spec.key)
        value = stored.get(spec.key)
        result = judged.get(spec.key)
        result = result if isinstance(result, dict) else None
        spec_limits = limit_map.get(spec.key)
        spec_limits = spec_limits if isinstance(spec_limits, dict) else None
        in_range = result.get("in_range") if result else None
        out = in_range is False
        override = result.get("override") if result else None
        override = override if isinstance(override, dict) else None
        reason = str(override.get("reason") or "").strip() if override else ""
        warning = ""
        review_note = ""
        if out:
            warning = _stored_warning(spec, value, spec_limits)
            if override:
                review_note = _REVIEW_NOTES.get(
                    str(override.get("status") or ""),
                    "Flagged for review.",
                )
            else:
                review_note = "Out of range, with no review reason."
        outcome = FieldOutcome(
            key=spec.key,
            entered=_format_stored(value),
            stored=value,
            warning=warning or None,
            range_text=describe_limits(spec_limits, spec.unit) or None,
            in_range=in_range if isinstance(in_range, bool) else None,
            out_of_range=out,
            reason=reason,
        )
        views.append(_view_from_spec(spec, outcome, reason_hint="", review_note=review_note))

    extras: list[FieldView] = []
    for key, value in stored.items():
        if key in known or value is None or value == "":
            continue
        extras.append(
            FieldView(
                key=str(key),
                label=str(key),
                section_key="__extra__",
                data_type="text",
                required=False,
                unit=None,
                help=None,
                multiline=False,
                options=(),
                value=_format_stored(value),
                display=_format_stored(value),
                range_text=None,
                error=None,
                warning=None,
                out_of_range=False,
                reason="",
                reason_hint="",
                review_note="",
            )
        )
    return views + extras


def group_sections(schema: FormSchema, views: list[FieldView]) -> list[SectionGroup]:
    by_section: dict[str, list[FieldView]] = {}
    for item in views:
        by_section.setdefault(item.section_key, []).append(item)
    groups: list[SectionGroup] = []
    seen: set[str] = set()
    for section in schema.sections:
        groups.append(SectionGroup(section=section, fields=by_section.get(section.key, [])))
        seen.add(section.key)
    leftover: list[FieldView] = []
    for key, items in by_section.items():
        if key not in seen:
            leftover.extend(items)
    if leftover:
        groups.append(
            SectionGroup(
                section=SectionSpec(
                    key="other",
                    label="Other fields",
                    requires_signature=False,
                    help=None,
                ),
                fields=leftover,
            )
        )
    return [group for group in groups if group.fields]


def display_stored(value: Any) -> str:
    return _format_stored(value)


def _view_from_spec(
    spec: FieldSpec,
    outcome: FieldOutcome,
    *,
    reason_hint: str,
    review_note: str,
) -> FieldView:
    display = _choice_label(spec, outcome.stored)
    if display is None:
        display = outcome.entered or "Not entered"
    return FieldView(
        key=spec.key,
        label=spec.label,
        section_key=spec.section_key,
        data_type=spec.data_type,
        required=spec.required,
        unit=spec.unit,
        help=spec.help,
        multiline=spec.multiline,
        options=spec.options,
        value=outcome.entered,
        display=display,
        range_text=outcome.range_text,
        error=outcome.error,
        warning=outcome.warning,
        out_of_range=outcome.out_of_range,
        reason=outcome.reason,
        reason_hint=reason_hint,
        review_note=review_note,
    )


def _judge_field(spec: FieldSpec, limits: Any, raw: str) -> FieldOutcome:
    entered = raw.strip() if isinstance(raw, str) else ""
    outcome = FieldOutcome(key=spec.key, entered=entered)
    limit_spec = _limits_for(spec, limits)
    if limit_spec is not None:
        outcome.range_text = describe_limits(limit_spec, spec.unit) or None

    if entered == "":
        if spec.required:
            outcome.error = f"{spec.label} is required."
        return outcome

    if spec.data_type == "text":
        if len(entered) > _TEXT_MAX:
            outcome.error = f"Use {_TEXT_MAX} characters or fewer for {spec.label}."
            outcome.stored = entered
            return outcome
        outcome.stored = entered
        return outcome

    if spec.data_type == "choice":
        allowed = {value for value, _label in spec.options}
        if entered not in allowed:
            outcome.error = f"Pick a listed choice for {spec.label}."
            return outcome
        outcome.stored = entered
        return outcome

    if spec.data_type == "date":
        try:
            date.fromisoformat(entered)
        except ValueError:
            outcome.error = f"Enter a valid date for {spec.label}."
            return outcome
        outcome.stored = entered
        return outcome

    try:
        number = _parse_decimal(entered)
    except ValueError:
        outcome.error = (
            f"Enter a whole number for {spec.label}."
            if spec.data_type == "integer"
            else f"Enter a number for {spec.label}."
        )
        outcome.stored = entered
        return outcome
    if spec.data_type == "integer":
        if number != number.to_integral_value():
            outcome.error = f"Enter a whole number for {spec.label}."
            outcome.stored = entered
            return outcome
        outcome.stored = int(number)
    else:
        outcome.stored = _json_number(number)

    if limit_spec is None:
        return outcome
    problem = _problem(number, limit_spec)
    outcome.in_range = problem is None
    outcome.out_of_range = problem is not None
    if problem is None:
        return outcome
    shown = _num(number)
    unit = f" {spec.unit}" if spec.unit else ""
    direction = "over" if problem == "high" else "under"
    outcome.warning = (
        f"{spec.label} is {shown}{unit}. That is {direction} the limit. Flagged for review."
    )
    return outcome


def _result_row(
    spec: FieldSpec,
    outcome: FieldOutcome,
    *,
    finalize: bool,
    approve_overrides: bool,
    actor_user_id: int,
    now: datetime,
) -> dict[str, Any] | None:
    if spec.data_type not in _NUMERIC or outcome.in_range is None:
        return None
    override = None
    if outcome.out_of_range and _usable_reason(outcome):
        status = OVERRIDE_PENDING
        reviewed_by = None
        reviewed_at = None
        if finalize and approve_overrides:
            status = OVERRIDE_APPROVED
            reviewed_by = actor_user_id
            reviewed_at = now.isoformat()
        override = {
            "reason": outcome.reason,
            "status": status,
            "requested_by": actor_user_id,
            "requested_at": now.isoformat(),
            "reviewed_by": reviewed_by,
            "reviewed_at": reviewed_at,
        }
    return {
        "value": outcome.stored,
        "in_range": outcome.in_range,
        "override": override,
    }


def _usable_reason(outcome: FieldOutcome) -> bool:
    return bool(outcome.reason) and len(outcome.reason) <= _REASON_MAX and outcome.error is None


def _keep_stored(spec: FieldSpec, outcome: FieldOutcome) -> bool:
    if outcome.stored is None:
        return False
    if spec.data_type == "choice" and outcome.error:
        return False
    if spec.data_type == "date" and outcome.error:
        return False
    return True


def _flags(results: dict[str, Any]) -> tuple[bool, bool]:
    blocking = False
    pending = False
    for field in results.values():
        if field.get("in_range") is not False:
            continue
        override = field.get("override")
        if not isinstance(override, dict) or not str(override.get("reason") or "").strip():
            blocking = True
            continue
        status = override.get("status")
        if status == OVERRIDE_PENDING:
            pending = True
        elif status == OVERRIDE_REJECTED:
            blocking = True
        elif status != OVERRIDE_APPROVED:
            blocking = True
    return blocking, pending


def _stored_warning(spec: FieldSpec, value: Any, limits: dict[str, Any] | None) -> str:
    unit = f" {spec.unit}" if spec.unit else ""
    shown = _format_stored(value)
    direction = "outside"
    if isinstance(value, (int, float)) and not isinstance(value, bool) and limits:
        try:
            problem = _problem(Decimal(str(value)), _limit_spec(spec.key, limits))
        except (SchemaError, InvalidOperation):
            problem = None
        if problem == "high":
            direction = "over"
        elif problem == "low":
            direction = "under"
    if direction == "outside":
        return f"{spec.label} is {shown}{unit}. That is outside the limit. Flagged for review."
    return f"{spec.label} is {shown}{unit}. That is {direction} the limit. Flagged for review."


def _limits_for(spec: FieldSpec, limits: Any) -> dict[str, Any] | None:
    if spec.data_type not in _NUMERIC or limits is None:
        return None
    if not isinstance(limits, dict):
        raise SchemaError(f"Limits for {spec.key} must be an object.")
    if "min" not in limits and "max" not in limits:
        return None
    return _limit_spec(spec.key, limits)


def _limit_spec(key: str, spec: Any) -> dict[str, Any]:
    if not isinstance(spec, dict):
        raise SchemaError(f"Limits for {key} must be an object.")
    if "min" not in spec and "max" not in spec:
        raise SchemaError(f"Limits for {key} need a min or a max.")
    for bound in ("min", "max"):
        if bound in spec and spec[bound] is not None:
            try:
                Decimal(str(spec[bound]))
            except InvalidOperation as exc:
                raise SchemaError(f"Limits for {key} must be numbers.") from exc
    return spec


def _problem(value: Decimal, limits: dict[str, Any]) -> str | None:
    low = _bound(limits, "min")
    high = _bound(limits, "max")
    if low is not None:
        if _inclusive(limits, "min_inclusive"):
            if value < low:
                return "low"
        elif value <= low:
            return "low"
    if high is not None:
        if _inclusive(limits, "max_inclusive"):
            if value > high:
                return "high"
        elif value >= high:
            return "high"
    return None


def _bound(spec: dict[str, Any], key: str) -> Decimal | None:
    if key not in spec or spec[key] is None:
        return None
    try:
        return Decimal(str(spec[key]))
    except InvalidOperation as exc:
        raise SchemaError(f"Limit {key} must be a number.") from exc


def _inclusive(spec: dict[str, Any], key: str) -> bool:
    if key not in spec:
        return True
    value = spec[key]
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        return bool(value)
    return True


def _parse_decimal(text: str) -> Decimal:
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError("not a number") from exc
    if not value.is_finite() or abs(value) > _MAX_ABS:
        raise ValueError("out of size")
    return value


def _json_number(value: Decimal) -> int | float:
    if value == value.to_integral_value():
        return int(value)
    return float(value)


def _num(value: Decimal) -> str:
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def _format_stored(value: Any) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        return _num(Decimal(str(value)))
    if isinstance(value, int):
        return str(value)
    return str(value)


def _choice_label(spec: FieldSpec, stored: Any) -> str | None:
    if spec.data_type != "choice" or stored is None or stored == "":
        return None
    for value, label in spec.options:
        if value == stored:
            return label
    return str(stored)


def _require_key(value: Any, kind: str) -> str:
    if not isinstance(value, str) or not _KEY.match(value):
        raise SchemaError(f"Each {kind} needs a short lowercase key.")
    return value


def _require_label(value: Any, key: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SchemaError(f"{key} needs a label.")
    return value.strip()


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise SchemaError("Help text and units must be text.")
    text = value.strip()
    return text or None


def _parse_options(
    key: str,
    data_type: str,
    raw: Any,
) -> tuple[tuple[str, str], ...]:
    if data_type != "choice":
        if raw not in (None, []):
            raise SchemaError(f"Field {key} does not use choices.")
        return ()
    if not isinstance(raw, list) or not raw:
        raise SchemaError(f"Field {key} needs a list of choices.")
    options: list[tuple[str, str]] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            raise SchemaError(f"Choices for {key} must be objects.")
        value = item.get("value")
        label = item.get("label")
        if not isinstance(value, str) or not value.strip():
            raise SchemaError(f"Each choice for {key} needs a value.")
        if not isinstance(label, str) or not label.strip():
            raise SchemaError(f"Each choice for {key} needs a label.")
        if value in seen:
            raise SchemaError(f"Duplicate choice {value} on {key}.")
        seen.add(value)
        options.append((value, label.strip()))
    return tuple(options)
