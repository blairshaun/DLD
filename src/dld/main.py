"""Dialysis Log Digitizer web application."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session

from dld.auth import (
    LoginRequired,
    apply_session_cookie,
    attempt_login,
    clear_auth_cookies,
    csrf_matches,
    find_valid_session,
    require_page_user,
    revoke_current_session,
)
from dld.db import get_db, init_engine, require_schema
from dld.forms import get_available_forms
from dld.integrity import install_integrity_guards
from dld.log_pages import router as log_router
from dld.log_service import forms_for_site
from dld.models import Site, User, UserSite
from dld.settings import get_settings
from dld.ui import STATIC_DIR, render, wants_html

install_integrity_guards()


@asynccontextmanager
async def lifespan(app: FastAPI):
    engine = init_engine()
    require_schema(engine)
    yield


app = FastAPI(title="DialysisLogDigitizer", lifespan=lifespan)
app.include_router(log_router)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.exception_handler(LoginRequired)
async def redirect_to_login(request: Request, exc: LoginRequired):
    return RedirectResponse(url="/login", status_code=303)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    if wants_html(request) and exc.status_code in {403, 404}:
        return render(
            request,
            "error.html",
            status_code=exc.status_code,
            message=str(exc.detail),
        )
    return JSONResponse(
        {"detail": exc.detail},
        status_code=exc.status_code,
        headers=exc.headers,
    )


def assigned_sites(db: Session, user: User) -> list[Site]:
    return list(
        db.scalars(
            select(Site)
            .join(UserSite, UserSite.site_id == Site.id)
            .where(UserSite.user_id == user.id, UserSite.revoked_at.is_(None))
            .order_by(Site.name)
        ).all()
    )


@app.get("/login", response_class=HTMLResponse)
def login_form(request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    if find_valid_session(
        db,
        request.cookies.get(settings.session_cookie_name),
        refresh=False,
    ):
        return RedirectResponse(url="/", status_code=303)
    return render(request, "login.html", error=None)


@app.post("/login")
def login_submit(
    request: Request,
    username: str = Form(""),
    password: str = Form(""),
    csrf_token: str = Form(""),
    db: Session = Depends(get_db),
):
    if not csrf_matches(request, csrf_token):
        return render(
            request,
            "login.html",
            status_code=400,
            error="The sign-in form expired. Refresh the page and try again.",
        )
    result = attempt_login(db, username, password)
    if not result.ok or result.token is None:
        return render(request, "login.html", status_code=401, error=result.message)
    response = RedirectResponse(url="/", status_code=303)
    apply_session_cookie(response, result.token)
    return response


@app.post("/logout")
def logout(
    request: Request,
    csrf_token: str = Form(""),
    db: Session = Depends(get_db),
):
    if not csrf_matches(request, csrf_token):
        return render(
            request,
            "error.html",
            status_code=400,
            message="The sign-out form expired. Refresh the page and try again.",
        )
    settings = get_settings()
    revoke_current_session(db, request.cookies.get(settings.session_cookie_name))
    response = RedirectResponse(url="/login", status_code=303)
    clear_auth_cookies(response)
    return response


@app.get("/", response_class=HTMLResponse)
def home(
    request: Request,
    user: User = Depends(require_page_user),
    db: Session = Depends(get_db),
):
    sites = assigned_sites(db, user)
    sole_site = sites[0] if len(sites) == 1 else None
    open_codes = [form.code for form in forms_for_site(db, sole_site)] if sole_site else []
    return render(
        request,
        "home.html",
        user=user,
        forms=get_available_forms(),
        sites=sites,
        sole_site=sole_site,
        open_codes=open_codes,
    )
