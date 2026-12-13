"""Drafts, validation, submit, and the role, site, and training gates."""

from datetime import datetime, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select

from dld.constants import (
    ACTION_FORM_DRAFT_DISCARDED,
    ACTION_FORM_DRAFT_SAVED,
    ACTION_FORM_SUBMITTED,
    ACTION_OVERRIDE_APPROVED,
    ACTION_OVERRIDE_REQUESTED,
)
from dld.db import utcnow
from dld.models import AuditLog, FormDefinition, FormSubmission, Site, TrainingRecord, User
from dld.seed import seed
from dld.time import local_today
from dld.training import training_is_current
from factories import make_assignment, make_form, make_site, make_user
from helpers import PASSWORD, csrf_from, login

CHICAGO = ZoneInfo("America/Chicago")


def clinic_day() -> str:
    return datetime.now(CHICAGO).date().isoformat()


def _audits(db, action: str) -> list[AuditLog]:
    db.rollback()
    return list(db.scalars(select(AuditLog).where(AuditLog.action == action)))


@pytest.fixture
def demo(client, db_session):
    seed(db_session)
    db_session.commit()
    site = db_session.scalar(select(Site).where(Site.code == "demo"))
    login(client, "tech", "tech-demo-1")
    return SimpleNamespace(client=client, db=db_session, site_id=site.id)


def open_draft(client, site_id, code, day, subject_key=""):
    page = client.get(f"/sites/{site_id}/forms/{code}")
    assert page.status_code == 200, page.text
    response = client.post(
        f"/sites/{site_id}/forms/{code}",
        data={
            "csrf_token": csrf_from(page.text),
            "log_date": day,
            "subject_key": subject_key,
        },
        follow_redirects=False,
    )
    assert response.status_code == 303, response.text
    return response.headers["location"]


def post_entry(client, url, **fields):
    page = client.get(url)
    assert page.status_code == 200, page.text
    data = {"csrf_token": csrf_from(page.text), **fields}
    return client.post(url.split("?", 1)[0], data=data, follow_redirects=False)


def test_technician_saves_a_draft_and_comes_back_to_it(demo):
    started = open_draft(demo.client, demo.site_id, "chlorine", clinic_day())
    opened = demo.client.get(started)

    assert "Draft started." in opened.text
    assert "Total Chlorine" in opened.text
    assert "Required" in opened.text
    assert "Acceptable: below 0.1 ppm." in opened.text
    assert "Machine Maintenance Log" not in opened.text
    assert 'hx-post="' in opened.text

    saved = post_entry(
        demo.client,
        started,
        intent="save",
        **{"field__total_chlorine": "0.05", "field__sample_point": "Loop return"},
    )
    assert saved.status_code == 303
    assert "notice=saved" in saved.headers["location"]
    again = demo.client.get(saved.headers["location"])

    assert "Draft saved." in again.text
    assert 'value="0.05"' in again.text
    assert "Loop return" in again.text

    created = [row for row in _audits(demo.db, ACTION_FORM_DRAFT_SAVED) if row.details.get("event") == "created"]
    updated = [row for row in _audits(demo.db, ACTION_FORM_DRAFT_SAVED) if row.details.get("event") == "saved"]
    assert len(created) == 1
    assert updated[-1].details["fields"] == ["sample_point", "total_chlorine"]
    assert updated[-1].site_id == demo.site_id


def test_submit_locks_the_log_and_a_supervisor_can_read_it(demo):
    url = open_draft(demo.client, demo.site_id, "chlorine", clinic_day()).split("?", 1)[0]
    blocked = post_entry(
        demo.client,
        url,
        intent="submit",
        **{"field__total_chlorine": "0.05"},
    )
    assert blocked.status_code == 422
    assert "Not submitted. Draft saved." in blocked.text
    assert "Sample point is required." in blocked.text

    submitted = post_entry(
        demo.client,
        url,
        intent="submit",
        **{"field__total_chlorine": "0.05", "field__sample_point": "Loop return"},
    )
    assert submitted.status_code == 303
    locked = demo.client.get(submitted.headers["location"])

    assert "Submitted. This log is now locked." in locked.text
    assert "Save draft" not in locked.text
    assert "Demo Technician" in locked.text
    assert "Loop return" in locked.text
    assert "amendment" in locked.text.lower()

    changed = post_entry(
        demo.client,
        url,
        intent="save",
        **{"field__total_chlorine": "9", "field__sample_point": "Changed"},
    )
    assert changed.status_code == 403
    demo.db.rollback()
    row = demo.db.scalars(select(FormSubmission)).one()
    assert row.status == "submitted"
    assert row.data["total_chlorine"] == pytest.approx(0.05)
    assert row.data["sample_point"] == "Loop return"
    assert row.validation_limits_snapshot["total_chlorine"]["max"] == 0.1
    assert row.validation_results["total_chlorine"]["in_range"] is True
    assert row.submitted_by is not None
    assert row.submitted_at is not None
    assert _audits(demo.db, ACTION_FORM_SUBMITTED)

    demo.client.post(
        "/logout",
        data={"csrf_token": csrf_from(demo.client.get("/").text)},
        follow_redirects=False,
    )
    login(demo.client, "supervisor", "supervisor-demo-1")
    reviewed = demo.client.get(f"/sites/{demo.site_id}")
    assert "Submitted" in reviewed.text
    opened = demo.client.get(url)
    assert opened.status_code == 200
    assert "Loop return" in opened.text
    assert "Save draft" not in opened.text


def test_chlorine_at_or_above_0_1_is_flagged_and_needs_a_reason(demo):
    url = open_draft(demo.client, demo.site_id, "chlorine", clinic_day()).split("?", 1)[0]
    warned = post_entry(
        demo.client,
        url,
        intent="submit",
        **{"field__total_chlorine": "0.1", "field__sample_point": "Loop return"},
    )

    assert warned.status_code == 422
    assert "Flagged for review" in warned.text
    assert "over the limit" in warned.text
    assert "out-of-range" in warned.text
    assert "Not submitted. Draft saved." in warned.text
    demo.db.rollback()
    row = demo.db.scalars(select(FormSubmission)).one()
    assert row.status == "draft"
    assert row.validation_results["total_chlorine"]["in_range"] is False
    assert row.has_blocking_exception is True

    sent = post_entry(
        demo.client,
        url,
        intent="submit",
        **{
            "field__total_chlorine": "0.1",
            "field__sample_point": "Loop return",
            "reason__total_chlorine": "Retest confirmed",
        },
    )
    assert sent.status_code == 303
    demo.db.rollback()
    row = demo.db.scalars(select(FormSubmission)).one()
    assert row.status == "submitted"
    assert row.has_pending_override is True
    assert row.has_blocking_exception is False
    override = row.validation_results["total_chlorine"]["override"]
    assert override["status"] == "pending_review"
    assert override["reason"] == "Retest confirmed"
    assert _audits(demo.db, ACTION_OVERRIDE_REQUESTED)

    demo.client.post(
        "/logout",
        data={"csrf_token": csrf_from(demo.client.get("/").text)},
        follow_redirects=False,
    )
    login(demo.client, "supervisor", "supervisor-demo-1")
    reviewed = demo.client.get(url)
    assert "Waiting for a supervisor to review this reading." in reviewed.text
    assert "Retest confirmed" in reviewed.text
    assert "Save draft" not in reviewed.text


def test_supervisor_reason_is_approved_on_submit(demo):
    demo.client.post(
        "/logout",
        data={"csrf_token": csrf_from(demo.client.get("/").text)},
        follow_redirects=False,
    )
    login(demo.client, "supervisor", "supervisor-demo-1")
    url = open_draft(demo.client, demo.site_id, "chlorine", clinic_day()).split("?", 1)[0]
    sent = post_entry(
        demo.client,
        url,
        intent="submit",
        **{
            "field__total_chlorine": "0.4",
            "field__sample_point": "Loop return",
            "reason__total_chlorine": "Known excursion",
        },
    )
    assert sent.status_code == 303
    demo.db.rollback()
    row = demo.db.scalars(select(FormSubmission)).one()
    override = row.validation_results["total_chlorine"]["override"]
    assert override["status"] == "approved"
    assert row.has_pending_override is False
    assert row.has_blocking_exception is False
    assert _audits(demo.db, ACTION_OVERRIDE_REQUESTED)
    assert _audits(demo.db, ACTION_OVERRIDE_APPROVED)


def test_field_check_warns_without_saving(demo):
    url = open_draft(demo.client, demo.site_id, "chlorine", clinic_day()).split("?", 1)[0]
    post_entry(
        demo.client,
        url,
        intent="save",
        **{"field__total_chlorine": "0.05", "field__sample_point": "Loop return"},
    )
    page = demo.client.get(url)
    entry_id = url.rstrip("/").rsplit("/", 1)[-1]
    checked = demo.client.post(
        f"/sites/{demo.site_id}/entries/{entry_id}/fields/total_chlorine/check",
        data={
            "csrf_token": csrf_from(page.text),
            "field__total_chlorine": "0.1",
            "field__sample_point": "Loop return",
        },
    )

    assert checked.status_code == 200
    assert "Flagged for review" in checked.text
    assert "<html" not in checked.text
    demo.db.rollback()
    row = demo.db.scalars(select(FormSubmission)).one()
    assert row.data["total_chlorine"] == pytest.approx(0.05)


def test_same_day_resumes_the_draft_and_blocks_a_second_submit(demo):
    first = open_draft(demo.client, demo.site_id, "chlorine", clinic_day())
    second = open_draft(demo.client, demo.site_id, "chlorine", clinic_day())
    assert first.split("?", 1)[0] == second.split("?", 1)[0]

    url = first.split("?", 1)[0]
    post_entry(
        demo.client,
        url,
        intent="submit",
        **{"field__total_chlorine": "0.05", "field__sample_point": "Loop return"},
    )
    again = open_draft(demo.client, demo.site_id, "chlorine", clinic_day())
    assert "notice=already-submitted" in again
    page = demo.client.get(again)
    assert "This day already has a submitted log." in page.text
    demo.db.rollback()
    assert demo.db.query(FormSubmission).count() == 1


def test_training_gates_chlorine_and_cwp_but_not_machine_disinfection(client, db_session, password_hash):
    seed(db_session)
    site = db_session.scalar(select(Site).where(Site.code == "demo"))
    admin = db_session.scalar(select(User).where(User.username == "admin"))
    trainee = make_user(db_session, password_hash, username="newtech", display_name="New Tech")
    make_assignment(db_session, trainee, site, admin)
    db_session.commit()
    login(client, "newtech", PASSWORD)

    chlorine = client.get(f"/sites/{site.id}/forms/chlorine")
    water = client.get(f"/sites/{site.id}/forms/cwp_water")
    machine = client.get(f"/sites/{site.id}/forms/machine_disinfection")

    assert "Total Chlorine Log training" in chlorine.text
    assert "CWP Daily Water Log training" in water.text
    assert "Open draft" not in chlorine.text
    assert "Open draft" in machine.text
    assert "Machine Maintenance Log" in machine.text
    assert "Station 1" in machine.text

    denied = client.post(
        f"/sites/{site.id}/forms/chlorine",
        data={"csrf_token": csrf_from(chlorine.text), "log_date": clinic_day(), "subject_key": ""},
        follow_redirects=False,
    )
    assert denied.status_code == 403
    db_session.rollback()
    assert db_session.query(FormSubmission).count() == 0

    opened = open_draft(client, site.id, "machine_disinfection", clinic_day(), "station-1")
    submitted = post_entry(
        client,
        opened,
        intent="submit",
        **{"field__cycle_completed": "yes", "field__contact_minutes": "30"},
    )
    assert submitted.status_code == 303
    db_session.rollback()
    row = db_session.scalars(select(FormSubmission)).one()
    assert row.subject_key == "station-1"
    assert row.status == "submitted"
    assert row.data["cycle_completed"] == "yes"


def test_expired_training_blocks_a_new_chlorine_log(client, db_session, password_hash):
    seed(db_session)
    site = db_session.scalar(select(Site).where(Site.code == "demo"))
    admin = db_session.scalar(select(User).where(User.username == "admin"))
    tech = make_user(
        db_session,
        password_hash,
        username="expiredtech",
        display_name="Expired Tech",
    )
    make_assignment(db_session, tech, site, admin)
    today = local_today("America/Chicago")
    db_session.add(
        TrainingRecord(
            user_id=tech.id,
            activity_code="total_chlorine_log",
            activity_name="Total Chlorine Log",
            completed_on=today - timedelta(days=365),
            expires_on=today,
            recorded_by=admin.id,
            recorded_at=utcnow(),
        )
    )
    db_session.commit()
    login(client, "expiredtech", PASSWORD)
    page = client.get(f"/sites/{site.id}/forms/chlorine")

    assert "expired" in page.text
    assert "Open draft" not in page.text


def test_training_is_current_until_the_expiration_date():
    row = SimpleNamespace(
        completed_on=datetime(2026, 1, 1).date(),
        expires_on=datetime(2027, 1, 1).date(),
    )
    assert training_is_current(row, row.completed_on) is True
    assert training_is_current(row, row.expires_on - timedelta(days=1)) is True
    assert training_is_current(row, row.expires_on) is False
    assert training_is_current(None, row.completed_on) is False


def test_site_isolation_and_unknown_form(demo):
    other = make_site(demo.db, code="clinic-b", name="Clinic B")
    demo.db.commit()
    denied = demo.client.get(f"/sites/{other.id}")
    missing = demo.client.get(f"/sites/{demo.site_id}/forms/not-a-form")
    future = demo.client.post(
        f"/sites/{demo.site_id}/forms/chlorine",
        data={
            "csrf_token": csrf_from(demo.client.get(f"/sites/{demo.site_id}/forms/chlorine").text),
            "log_date": "2099-01-01",
            "subject_key": "",
        },
    )

    assert denied.status_code == 403
    assert missing.status_code == 404
    assert "Form not found" in missing.text
    assert future.status_code == 400
    assert "cannot be in the future" in future.text
    demo.db.rollback()
    assert demo.db.query(FormSubmission).count() == 0


def test_administrator_can_view_but_not_fill_in_a_log(demo):
    url = open_draft(demo.client, demo.site_id, "chlorine", clinic_day()).split("?", 1)[0]
    post_entry(
        demo.client,
        url,
        intent="submit",
        **{"field__total_chlorine": "0.05", "field__sample_point": "Loop return"},
    )
    demo.client.post(
        "/logout",
        data={"csrf_token": csrf_from(demo.client.get("/").text)},
        follow_redirects=False,
    )
    login(demo.client, "admin", "admin-demo-1")
    viewed = demo.client.get(url)
    opening = demo.client.get(f"/sites/{demo.site_id}/forms/cwp_water")

    assert viewed.status_code == 200
    assert "Loop return" in viewed.text
    assert "Save draft" not in viewed.text
    assert "do not have permission" in opening.text
    assert "Open draft" not in opening.text


def test_discard_removes_an_unsigned_draft(demo):
    url = open_draft(demo.client, demo.site_id, "chlorine", clinic_day()).split("?", 1)[0]
    response = post_entry(demo.client, url, intent="discard")

    assert response.status_code == 303
    assert response.headers["location"].endswith(f"/sites/{demo.site_id}")
    demo.db.rollback()
    assert demo.db.query(FormSubmission).count() == 0
    assert _audits(demo.db, ACTION_FORM_DRAFT_DISCARDED)


def test_machine_log_rejects_an_unknown_machine(demo):
    page = demo.client.get(f"/sites/{demo.site_id}/forms/machine_disinfection")
    response = demo.client.post(
        f"/sites/{demo.site_id}/forms/machine_disinfection",
        data={
            "csrf_token": csrf_from(page.text),
            "log_date": clinic_day(),
            "subject_key": "not-a-station",
        },
    )

    assert response.status_code == 400
    assert "Pick a machine" in response.text


def test_custom_template_renders_without_a_python_layout(client, db_session, password_hash):
    admin = make_user(db_session, password_hash, username="admin", role="administrator")
    tech = make_user(db_session, password_hash, username="tech", role="technician")
    site = make_site(db_session, code="clinic-a", name="Clinic A")
    site.config = {"required_form_codes": ["acid_mix"]}
    form = make_form(db_session, code="acid_mix", name="Acid Mix Log", repeat_per="site")
    form.field_schema = {
        "sections": [{"key": "mix", "label": "Mix", "requires_signature": True}],
        "fields": [
            {
                "key": "batch_ph",
                "label": "Batch pH <script>bad</script>",
                "section_key": "mix",
                "data_type": "number",
                "required": True,
                "unit": "pH",
            }
        ],
    }
    form.validation_limits = {"batch_ph": {"min": 1, "max": 3}}
    make_assignment(db_session, tech, site, admin)
    db_session.commit()
    login(client, "tech", PASSWORD)

    page = client.get(f"/sites/{site.id}")
    assert "Acid Mix Log" in page.text
    assert "Chlorine Log" not in page.text

    url = open_draft(client, site.id, "acid_mix", clinic_day())
    opened = client.get(url)
    assert "Batch pH" in opened.text
    assert "<script>bad</script>" not in opened.text
    assert "Total Chlorine" not in opened.text

    saved = post_entry(client, url, intent="save", **{"field__batch_ph": "4"})
    assert saved.status_code == 303
    again = client.get(saved.headers["location"])
    assert "Flagged for review" in again.text
    assert "Acceptable: 1 to 3 pH." in again.text


def test_inactive_clinic_does_not_take_a_new_draft(demo):
    site = demo.db.get(Site, demo.site_id)
    site.is_active = False
    site.updated_at = utcnow()
    demo.db.commit()
    page = demo.client.get(f"/sites/{demo.site_id}/forms/chlorine")

    assert page.status_code == 200
    assert "not accepting new logs" in page.text
    assert "Open draft" not in page.text


def test_csrf_failure_does_not_save(demo):
    response = demo.client.post(
        f"/sites/{demo.site_id}/forms/chlorine",
        data={"csrf_token": "nope", "log_date": clinic_day(), "subject_key": ""},
        follow_redirects=False,
    )

    assert response.status_code == 400
    demo.db.rollback()
    assert demo.db.query(FormSubmission).count() == 0


def test_draft_picks_up_a_new_limit_without_changing_a_submitted_snapshot(demo):
    url = open_draft(demo.client, demo.site_id, "chlorine", clinic_day()).split("?", 1)[0]
    post_entry(
        demo.client,
        url,
        intent="save",
        **{"field__total_chlorine": "0.05", "field__sample_point": "Loop return"},
    )
    definition = demo.db.scalar(select(FormDefinition).where(FormDefinition.code == "chlorine"))
    definition.validation_limits = {"total_chlorine": {"min": 0, "max": 0.01, "max_inclusive": False}}
    definition.version = 2
    demo.db.commit()

    draft_page = demo.client.get(url)
    assert "Acceptable: below 0.01 ppm." in draft_page.text
    assert "Flagged for review" in draft_page.text

    post_entry(
        demo.client,
        url,
        intent="submit",
        **{
            "field__total_chlorine": "0.05",
            "field__sample_point": "Loop return",
            "reason__total_chlorine": "Limit changed after the reading",
        },
    )
    demo.db.rollback()
    row = demo.db.scalars(select(FormSubmission)).one()
    assert row.validation_limits_snapshot["total_chlorine"]["max"] == 0.01
    assert row.definition_version == 2
    assert row.validation_results["total_chlorine"]["in_range"] is False
