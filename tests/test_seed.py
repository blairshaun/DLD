"""Demo clinic seed and the local run instructions."""

from pathlib import Path

from sqlalchemy import func, select

from dld.forms import get_available_forms
from dld.models import FormDefinition, TrainingRecord, User, UserSite
from dld.passwords import verify_password
from dld.seed import DEMO_USERS, seed
from helpers import login

ROOT = Path(__file__).resolve().parents[1]


def test_seed_is_idempotent_and_can_sign_in(client, db_session):
    seed(db_session)
    db_session.commit()
    seed(db_session)
    db_session.commit()

    usernames = set(db_session.scalars(select(User.username)))
    assert usernames == {"tech", "supervisor", "admin"}
    assert db_session.scalar(select(func.count()).select_from(FormDefinition)) == 3
    assert db_session.scalar(select(func.count()).select_from(UserSite)) == 3
    assert db_session.scalar(select(func.count()).select_from(TrainingRecord)) == 6

    tech = db_session.scalar(select(User).where(User.username == "tech"))
    assert verify_password(tech.password_hash, "tech-demo-1")
    assert tech.password_hash.startswith("$argon2id$")

    chlorine = db_session.scalar(select(FormDefinition).where(FormDefinition.code == "chlorine"))
    machine = db_session.scalar(
        select(FormDefinition).where(FormDefinition.code == "machine_disinfection")
    )
    water = db_session.scalar(select(FormDefinition).where(FormDefinition.code == "cwp_water"))
    assert chlorine.training_activity_code == "total_chlorine_log"
    assert chlorine.repeat_per == "site"
    assert chlorine.validation_limits["total_chlorine"]["max"] == 0.1
    assert chlorine.validation_limits["total_chlorine"]["max_inclusive"] is False
    assert any(field["key"] == "total_chlorine" for field in chlorine.field_schema["fields"])
    assert machine.field_schema["fields"]
    assert machine.field_schema["also_known_as"] == "Machine Maintenance Log"
    assert water.field_schema["fields"]
    assert machine.training_activity_code is None
    assert machine.repeat_per == "equipment"
    assert water.training_activity_code == "cwp_daily_water_log"
    assert {form["id"] for form in get_available_forms()} == {"chlorine", "machine_disinfection", "cwp_water"}

    login(client, "tech", "tech-demo-1")
    home = client.get("/")
    assert home.status_code == 200
    assert "Demo Clinic" in home.text
    assert "Demo Technician" in home.text


def test_seed_fills_empty_templates_and_keeps_edited_ones(db_session):
    seed(db_session)
    db_session.commit()
    chlorine = db_session.scalar(select(FormDefinition).where(FormDefinition.code == "chlorine"))
    chlorine.field_schema = {"sections": [], "fields": []}
    chlorine.validation_limits = {}
    db_session.commit()

    seed(db_session)
    db_session.commit()
    db_session.refresh(chlorine)

    assert chlorine.validation_limits["total_chlorine"]["max"] == 0.1
    chlorine.field_schema = {
        "sections": [{"key": "main", "label": "Main", "requires_signature": True}],
        "fields": [
            {
                "key": "total_chlorine",
                "label": "Total Chlorine",
                "section_key": "main",
                "data_type": "number",
                "required": True,
            }
        ],
    }
    chlorine.validation_limits = {"total_chlorine": {"max": 5}}
    db_session.commit()

    seed(db_session)
    db_session.commit()
    db_session.refresh(chlorine)

    assert chlorine.validation_limits["total_chlorine"]["max"] == 5


def test_readme_lists_the_local_commands_and_demo_passwords():
    readme = (ROOT / "README.md").read_text()
    for snippet in (
        'pip install -e ".[dev]"',
        "alembic upgrade head",
        "python -m dld.seed",
        "uvicorn dld.main:app --reload --host 127.0.0.1 --port 8000",
        "pytest",
        "DLD_DATABASE_URL",
        "DLD_SESSION_SECURE",
    ):
        assert snippet in readme
    for spec in DEMO_USERS:
        assert spec["username"] in readme
        assert spec["password"] in readme
