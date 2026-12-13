"""Shared test helpers."""

from __future__ import annotations

import re

from fastapi.testclient import TestClient

PASSWORD = "test-password-1"
_CSRF = re.compile(r'name="csrf_token" value="([^"]+)"')


def csrf_from(html: str) -> str:
    match = _CSRF.search(html)
    assert match is not None, html
    return match.group(1)


def login(client: TestClient, username: str, password: str) -> object:
    page = client.get("/login")
    assert page.status_code == 200, page.text
    response = client.post(
        "/login",
        data={
            "username": username,
            "password": password,
            "csrf_token": csrf_from(page.text),
        },
        follow_redirects=False,
    )
    assert response.status_code == 303, response.text
    return response
