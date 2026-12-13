from dld.main import get_available_forms


def test_get_available_forms_returns_three_forms():
    forms = get_available_forms()

    assert len(forms) == 3


def test_get_available_forms_includes_required_form_names():
    forms = get_available_forms()
    form_names = [form["name"] for form in forms]

    assert "Chlorine Log" in form_names
    assert "Daily Machine Disinfection Log" in form_names
    assert "CWP Daily Water Log" in form_names


def test_home_redirects_anonymous_visitors_to_login(client):
    response = client.get("/", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_home_page_displays_all_three_forms(auth_client):
    response = auth_client.get("/")

    assert response.status_code == 200
    assert "Chlorine Log" in response.text
    assert "Daily Machine Disinfection Log" in response.text
    assert "CWP Daily Water Log" in response.text


def test_selecting_form_opens_its_placeholder_page(auth_client):
    response = auth_client.get("/forms/chlorine")

    assert response.status_code == 200
    assert "Chlorine Log" in response.text
    assert "not yet implemented" in response.text


def test_unknown_form_is_not_found(auth_client):
    response = auth_client.get("/forms/not-a-form")

    assert response.status_code == 404
    assert "Form not found" in response.text


def test_form_page_requires_sign_in(client):
    response = client.get("/forms/chlorine", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/login"
