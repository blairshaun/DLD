from fastapi.testclient import TestClient

from dld.main import app, get_available_forms


def test_get_available_forms_returns_three_forms():
    forms = get_available_forms()

    assert len(forms) == 3


def test_get_available_forms_includes_required_form_names():
    forms = get_available_forms()

    form_names = [form["name"] for form in forms]

    assert "Chlorine Log" in form_names
    assert "Daily Machine Disinfection Log" in form_names
    assert "CWP Daily Water Log" in form_names

    from fastapi.testclient import TestClient

from dld.main import app, get_available_forms

client = TestClient(app)


def test_get_available_forms_returns_three_forms():
    forms = get_available_forms()

    assert len(forms) == 3


def test_get_available_forms_includes_required_form_names():
    forms = get_available_forms()

    form_names = [form["name"] for form in forms]

    assert "Chlorine Log" in form_names
    assert "Daily Machine Disinfection Log" in form_names
    assert "CWP Daily Water Log" in form_names


def test_home_page_displays_all_three_forms():
    response = client.get("/")

    assert response.status_code == 200
    assert "Chlorine Log" in response.text
    assert "Daily Machine Disinfection Log" in response.text
    assert "CWP Daily Water Log" in response.text


def test_selecting_form_opens_its_placeholder_page():
    response = client.get("/forms/chlorine")

    assert response.status_code == 200
    assert "Chlorine Log" in response.text
    assert "not yet implemented" in response.text