"""Shared HTML rendering."""

from __future__ import annotations

from pathlib import Path

from fastapi import Request
from fastapi.templating import Jinja2Templates

from dld.auth import apply_csrf_cookie, csrf_token_for

TEMPLATES = Jinja2Templates(directory=str(Path(__file__).resolve().parent / "templates"))
STATIC_DIR = Path(__file__).resolve().parent / "static"


def render(request: Request, template_name: str, *, status_code: int = 200, **context):
    token, fresh = csrf_token_for(request)
    context["csrf_token"] = token
    response = TEMPLATES.TemplateResponse(
        request,
        template_name,
        context,
        status_code=status_code,
    )
    if fresh:
        apply_csrf_cookie(response, token)
    return response


def wants_html(request: Request) -> bool:
    return "text/html" in request.headers.get("accept", "")


async def posted_form(request: Request) -> dict[str, str]:
    """Read a normal form post. File uploads are ignored."""
    raw = await request.form()
    parsed: dict[str, str] = {}
    for key, value in raw.multi_items():
        if isinstance(value, str):
            parsed[key] = value
    return parsed
