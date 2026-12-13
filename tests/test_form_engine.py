"""The form engine follows the JSON template, not a form name."""

from datetime import datetime, timezone
from pathlib import Path

from dld.form_engine import judge, validate_template

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 13, tzinfo=timezone.utc)


def test_engine_source_does_not_name_the_paper_logs():
    for name in ("form_engine.py", "log_service.py", "log_pages.py"):
        source = (ROOT / "src" / "dld" / name).read_text(encoding="utf-8")
        for word in ("chlorine", "cwp_water", "machine_disinfection", "Machine Maintenance"):
            assert word not in source


def test_placeholder_chlorine_limit_flags_0_1_and_accepts_below():
    document = _template("chlorine")
    schema = validate_template(
        _schema_document(document),
        document["validation_limits"],
    )
    low = _judge(schema, document["validation_limits"], {"total_chlorine": "0.05", "sample_point": "Loop"})
    high = _judge(schema, document["validation_limits"], {"total_chlorine": "0.1", "sample_point": "Loop"})
    same = _judge(schema, document["validation_limits"], {"total_chlorine": "0.10", "sample_point": "Loop"})

    assert low.can_submit is True
    assert low.validation_results["total_chlorine"]["in_range"] is True
    assert low.has_blocking_exception is False
    assert "Flagged for review" not in (low.outcomes["total_chlorine"].warning or "")

    for judged in (high, same):
        assert judged.can_submit is False
        assert judged.validation_results["total_chlorine"]["in_range"] is False
        assert judged.validation_results["total_chlorine"]["value"] == 0.1
        assert judged.has_blocking_exception is True
        assert "over the limit" in judged.outcomes["total_chlorine"].warning
        assert "Flagged for review" in judged.outcomes["total_chlorine"].warning
        assert judged.outcomes["total_chlorine"].range_text == "Acceptable: below 0.1 ppm."


def test_out_of_range_value_can_be_submitted_only_with_a_reason():
    document = _template("chlorine")
    schema = validate_template(_schema_document(document), document["validation_limits"])
    missing = _judge(
        schema,
        document["validation_limits"],
        {"total_chlorine": "0.2", "sample_point": "Loop"},
        finalize=True,
    )
    kept = _judge(
        schema,
        document["validation_limits"],
        {"total_chlorine": "0.2", "sample_point": "Loop"},
        reasons={"total_chlorine": "  Retest confirmed  "},
        finalize=True,
    )
    approved = _judge(
        schema,
        document["validation_limits"],
        {"total_chlorine": "0.2", "sample_point": "Loop"},
        reasons={"total_chlorine": "Retest confirmed"},
        finalize=True,
        approve=True,
    )

    assert missing.can_submit is False
    assert missing.validation_results["total_chlorine"]["override"] is None
    assert kept.can_submit is True
    assert kept.has_pending_override is True
    assert kept.has_blocking_exception is False
    assert kept.validation_results["total_chlorine"]["override"]["status"] == "pending_review"
    assert kept.validation_results["total_chlorine"]["override"]["reason"] == "Retest confirmed"
    assert approved.validation_results["total_chlorine"]["override"]["status"] == "approved"
    assert approved.validation_results["total_chlorine"]["override"]["reviewed_by"] == 7
    assert approved.has_pending_override is False
    assert approved.has_blocking_exception is False


def test_required_type_and_choice_rules_come_from_the_template():
    schema = validate_template(
        {
            "sections": [{"key": "main", "label": "Main", "requires_signature": False}],
            "fields": [
                {
                    "key": "reading",
                    "label": "Reading",
                    "section_key": "main",
                    "data_type": "integer",
                    "required": True,
                    "unit": "minutes",
                },
                {
                    "key": "done",
                    "label": "Done",
                    "section_key": "main",
                    "data_type": "choice",
                    "required": True,
                    "options": [{"value": "yes", "label": "Yes"}, {"value": "no", "label": "No"}],
                },
                {
                    "key": "note",
                    "label": "Note",
                    "section_key": "main",
                    "data_type": "text",
                    "required": False,
                },
            ],
        },
        {"reading": {"min": 0, "max": 240}},
    )
    blank = _judge(schema, {"reading": {"min": 0, "max": 240}}, {})
    bad = _judge(
        schema,
        {"reading": {"min": 0, "max": 240}},
        {"reading": "10.5", "done": "maybe", "note": "ok", "extra": "ignored"},
    )
    high = _judge(
        schema,
        {"reading": {"min": 0, "max": 240}},
        {"reading": "241", "done": "yes"},
    )
    good = _judge(
        schema,
        {"reading": {"min": 0, "max": 240}},
        {"reading": "240", "done": "yes"},
    )

    assert "Reading is required." in [blank.outcomes["reading"].error]
    assert bad.can_submit is False
    assert bad.outcomes["reading"].error == "Enter a whole number for Reading."
    assert bad.outcomes["done"].error == "Pick a listed choice for Done."
    assert "extra" not in bad.data
    assert high.outcomes["reading"].out_of_range is True
    assert high.validation_results["reading"]["in_range"] is False
    assert good.can_submit is True
    assert good.data == {"reading": 240, "done": "yes"}
    assert good.validation_results["reading"]["in_range"] is True
    assert good.outcomes["reading"].range_text == "Acceptable: 0 to 240 minutes."


def test_negative_chlorine_is_under_the_limit():
    document = _template("chlorine")
    schema = validate_template(_schema_document(document), document["validation_limits"])
    judged = _judge(
        schema,
        document["validation_limits"],
        {"total_chlorine": "-0.1", "sample_point": "Loop"},
    )

    assert judged.outcomes["total_chlorine"].out_of_range is True
    assert "under the limit" in judged.outcomes["total_chlorine"].warning


def test_unknown_posted_text_is_not_stored():
    document = _template("cwp_water")
    schema = validate_template(_schema_document(document), document["validation_limits"])
    judged = _judge(
        schema,
        document["validation_limits"],
        {"conductivity": "5", "temperature": "", "notes": "  calm  ", "mystery": "nope"},
    )

    assert judged.can_submit is True
    assert judged.data["conductivity"] == 5
    assert judged.data["notes"] == "calm"
    assert "temperature" not in judged.data
    assert "mystery" not in judged.data
    assert judged.validation_results["conductivity"]["in_range"] is True


def _template(code: str) -> dict:
    import json

    path = ROOT / "src" / "dld" / "form_templates" / f"{code}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _schema_document(document: dict) -> dict:
    schema = {"sections": document["sections"], "fields": document["fields"]}
    if document.get("also_known_as"):
        schema["also_known_as"] = document["also_known_as"]
    return schema


def _judge(schema, limits, values, reasons=None, *, finalize=False, approve=False):
    return judge(
        schema,
        limits,
        values,
        reasons or {},
        finalize=finalize,
        approve_overrides=approve,
        actor_user_id=7,
        now=NOW,
    )
