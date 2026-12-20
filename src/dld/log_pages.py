"""Clinic pages for opening, drafting, and submitting logs."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dld.auth import csrf_matches, require_page_user, require_site_assignment
from dld.constants import (
    REPEAT_EQUIPMENT,
    ROLE_SUPERVISOR,
    STATUS_ARCHIVED,
    STATUS_DRAFT,
    STATUS_SUBMITTED,
)
from dld.db import get_db, utcnow
from dld.form_engine import (
    SchemaError,
    display_stored,
    group_sections,
    judge,
    parse_schema,
    views_for_draft,
    views_for_record,
)
from dld.integrity import RecordImmutableError
from dld.log_service import (
    STATUS_LABELS,
    LogError,
    create_or_resume,
    discard_draft,
    equipment_choices,
    format_timestamp,
    forms_for_site,
    machine_name,
    save_draft,
    schema_for,
    site_today,
    split_posted,
    submit_log,
    writer_block_message,
)
from dld.models import FormDefinition, FormSubmission, Site, User
from dld.ui import posted_form, render, wants_html

router = APIRouter()


def _site_or_error(db: Session, user: User, site_id: int) -> Site:
    require_site_assignment(db, user, site_id)
    site = db.get(Site, site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found")
    return site


def _definition_for_site(db: Session, site: Site, code: str) -> FormDefinition:
    for form in forms_for_site(db, site):
        if form.code == code:
            return form
    raise HTTPException(status_code=404, detail="Form not found")


def _entry_for_site(db: Session, site: Site, entry_id: int) -> tuple[FormSubmission, FormDefinition]:
    row = db.get(FormSubmission, entry_id)
    if row is None or row.site_id != site.id:
        raise HTTPException(status_code=404, detail="Log not found")
    definition = db.get(FormDefinition, row.form_definition_id)
    if definition is None:
        raise HTTPException(status_code=404, detail="Log not found")
    return row, definition


def _expired(request: Request):
    return render(
        request,
        "error.html",
        status_code=400,
        message="This form expired. Refresh the page and try again.",
    )


def _commit(db: Session) -> None:
    try:
        db.commit()
    except RecordImmutableError:
        db.rollback()
        raise


def _http_error(request: Request, exc: LogError):
    if wants_html(request):
        return render(request, "error.html", status_code=exc.status_code, message=exc.message)
    raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def _alias(definition: FormDefinition) -> str | None:
    try:
        return parse_schema(definition.field_schema).also_known_as
    except SchemaError:
        return None


@router.get("/sites/{site_id}")
def site_page(
    site_id: int,
    request: Request,
    user: User = Depends(require_page_user),
    db: Session = Depends(get_db),
):
    site = _site_or_error(db, user, site_id)
    forms = []
    for form in forms_for_site(db, site):
        forms.append(
            {
                "code": form.code,
                "name": form.name,
                "also_known_as": _alias(form),
            }
        )
    rows = list(
        db.scalars(
            select(FormSubmission)
            .where(
                FormSubmission.site_id == site.id,
                FormSubmission.amends_submission_id.is_(None),
            )
            .order_by(FormSubmission.log_date.desc(), FormSubmission.id.desc())
        ).all()
    )
    needed = {row.form_definition_id for row in rows}
    definitions = {}
    if needed:
        definitions = {
            item.id: item
            for item in db.scalars(select(FormDefinition).where(FormDefinition.id.in_(needed)))
        }
    drafts = []
    submitted = []
    for row in rows:
        definition = definitions.get(row.form_definition_id)
        item = {
            "href": f"/sites/{site.id}/entries/{row.id}",
            "name": definition.name if definition is not None else "Log",
            "when": row.log_date.strftime("%d %b %Y"),
            "subject": machine_name(site, row.subject_key),
            "status": STATUS_LABELS.get(row.status, row.status),
        }
        if row.status == STATUS_DRAFT:
            drafts.append(item)
        elif row.status in {STATUS_SUBMITTED, STATUS_ARCHIVED}:
            submitted.append(item)
    return render(
        request,
        "site.html",
        user=user,
        site=site,
        forms=forms,
        drafts=drafts,
        submitted=submitted,
    )


def _open_context(db: Session, user: User, site: Site, definition: FormDefinition) -> dict:
    equipment = equipment_choices(site) if definition.repeat_per == REPEAT_EQUIPMENT else []
    try:
        today = site_today(site)
    except LogError as exc:
        today_text = ""
        block = exc.message
    else:
        today_text = today.isoformat()
        block = writer_block_message(db, user, site, definition, today)
    schema_error = None
    try:
        schema_for(definition)
    except LogError as exc:
        schema_error = exc.message
    return {
        "user": user,
        "site": site,
        "definition": definition,
        "also_known_as": _alias(definition),
        "equipment": equipment,
        "needs_machine": definition.repeat_per == REPEAT_EQUIPMENT,
        "default_date": today_text,
        "block": block,
        "schema_error": schema_error,
        "error": None,
    }


@router.get("/sites/{site_id}/forms/{code}")
def open_log_form(
    site_id: int,
    code: str,
    request: Request,
    user: User = Depends(require_page_user),
    db: Session = Depends(get_db),
):
    site = _site_or_error(db, user, site_id)
    definition = _definition_for_site(db, site, code)
    return render(request, "open_log.html", **_open_context(db, user, site, definition))


@router.post("/sites/{site_id}/forms/{code}")
def open_log_submit(
    site_id: int,
    code: str,
    request: Request,
    form: dict[str, str] = Depends(posted_form),
    user: User = Depends(require_page_user),
    db: Session = Depends(get_db),
):
    if not csrf_matches(request, form.get("csrf_token", "")):
        return _expired(request)
    site = _site_or_error(db, user, site_id)
    definition = _definition_for_site(db, site, code)
    try:
        entry, notice = create_or_resume(
            db,
            user=user,
            site=site,
            definition=definition,
            log_date_raw=form.get("log_date", ""),
            subject_key_raw=form.get("subject_key", ""),
        )
        _commit(db)
    except LogError as exc:
        db.rollback()
        context = _open_context(db, user, site, definition)
        if exc.status_code == 400:
            context["error"] = exc.message
        else:
            context["block"] = exc.message
        return render(request, "open_log.html", status_code=exc.status_code, **context)
    except (IntegrityError, RecordImmutableError):
        db.rollback()
        context = _open_context(db, user, site, definition)
        context["block"] = "That log could not be started. Try again."
        return render(request, "open_log.html", status_code=409, **context)
    url = f"/sites/{site.id}/entries/{entry.id}"
    if notice == "created":
        url += "?notice=started"
    elif notice == "already-submitted":
        url += "?notice=already-submitted"
    return RedirectResponse(url, status_code=303)


def _stored_inputs(submission: FormSubmission) -> tuple[dict[str, str], dict[str, str]]:
    values = {
        str(key): display_stored(value) for key, value in (submission.data or {}).items()
    }
    reasons: dict[str, str] = {}
    for key, result in (submission.validation_results or {}).items():
        if not isinstance(result, dict):
            continue
        override = result.get("override")
        if isinstance(override, dict) and override.get("reason"):
            reasons[str(key)] = str(override["reason"])
    return values, reasons


def _notice(code: str | None, status: str) -> tuple[str, str] | None:
    if code == "started" and status == STATUS_DRAFT:
        return "Draft started.", "success"
    if code == "saved" and status == STATUS_DRAFT:
        return "Draft saved.", "success"
    if code == "submitted" and status == STATUS_SUBMITTED:
        return "Submitted. This log is now locked.", "success"
    if code == "already-submitted" and status in {STATUS_SUBMITTED, STATUS_ARCHIVED}:
        return "This day already has a submitted log.", "notice"
    return None


def _entry_response(
    request: Request,
    db: Session,
    user: User,
    site: Site,
    definition: FormDefinition,
    submission: FormSubmission,
    *,
    banner: tuple[str, str] | None = None,
    status_code: int = 200,
    judgment=None,
):
    locked = submission.status != STATUS_DRAFT
    block = None
    editable = False
    if not locked and submission.amends_submission_id is None:
        try:
            today = site_today(site)
        except LogError as exc:
            block = exc.message
        else:
            block = writer_block_message(db, user, site, definition, today)
        editable = block is None
    try:
        schema = schema_for(definition)
    except LogError as exc:
        return render(
            request,
            "entry.html",
            status_code=exc.status_code,
            user=user,
            site=site,
            definition=definition,
            entry=submission,
            also_known_as=None,
            groups=[],
            editable=False,
            locked=locked,
            block=None,
            schema_error=exc.message,
            banner=None,
            machine="",
            status_label=STATUS_LABELS.get(submission.status, submission.status),
            log_date=submission.log_date.strftime("%d %b %Y"),
            submitted_line="",
        )
    approve = user.role == ROLE_SUPERVISOR
    if not locked:
        if judgment is None:
            values, reasons = _stored_inputs(submission)
            judgment = judge(
                schema,
                definition.validation_limits,
                values,
                reasons,
                finalize=False,
                approve_overrides=False,
                actor_user_id=user.id,
                now=utcnow(),
            )
        views = views_for_draft(schema, judgment, approve_overrides=approve and editable)
    else:
        views = views_for_record(
            schema,
            submission.data,
            submission.validation_results,
            submission.validation_limits_snapshot or {},
        )
    submitted_line = ""
    if submission.submitted_at is not None and submission.submitted_by is not None:
        person = db.get(User, submission.submitted_by)
        name = person.display_name if person is not None else "Unknown user"
        submitted_line = f"Submitted by {name} on {format_timestamp(submission.submitted_at)}."
    return render(
        request,
        "entry.html",
        status_code=status_code,
        user=user,
        site=site,
        definition=definition,
        entry=submission,
        also_known_as=schema.also_known_as,
        groups=group_sections(schema, views),
        editable=editable,
        locked=locked,
        block=block,
        schema_error=None,
        banner=banner,
        machine=machine_name(site, submission.subject_key),
        status_label=STATUS_LABELS.get(submission.status, submission.status),
        log_date=submission.log_date.strftime("%d %b %Y"),
        submitted_line=submitted_line,
    )


@router.get("/sites/{site_id}/entries/{entry_id}")
def entry_page(
    site_id: int,
    entry_id: int,
    request: Request,
    notice: str = "",
    user: User = Depends(require_page_user),
    db: Session = Depends(get_db),
):
    site = _site_or_error(db, user, site_id)
    submission, definition = _entry_for_site(db, site, entry_id)
    try:
        return _entry_response(
            request,
            db,
            user,
            site,
            definition,
            submission,
            banner=_notice(notice or None, submission.status),
        )
    except SchemaError as exc:
        return render(
            request,
            "error.html",
            status_code=500,
            message="This log template cannot be shown. Ask an administrator to check the form definition.",
        )


@router.post("/sites/{site_id}/entries/{entry_id}")
def entry_submit(
    site_id: int,
    entry_id: int,
    request: Request,
    form: dict[str, str] = Depends(posted_form),
    user: User = Depends(require_page_user),
    db: Session = Depends(get_db),
):
    if not csrf_matches(request, form.get("csrf_token", "")):
        return _expired(request)
    site = _site_or_error(db, user, site_id)
    submission, definition = _entry_for_site(db, site, entry_id)
    intent = form.get("intent") or "save"
    values, reasons = split_posted(form)
    try:
        if intent == "discard":
            discard_draft(
                db,
                user=user,
                site=site,
                definition=definition,
                submission=submission,
            )
            _commit(db)
            return RedirectResponse(f"/sites/{site.id}", status_code=303)
        if intent == "submit":
            ok, judgment = submit_log(
                db,
                user=user,
                site=site,
                definition=definition,
                submission=submission,
                values=values,
                reasons=reasons,
            )
            _commit(db)
            if ok:
                return RedirectResponse(
                    f"/sites/{site.id}/entries/{submission.id}?notice=submitted",
                    status_code=303,
                )
            message = "Not submitted. Draft saved. Fix the messages below."
            if judgment.summary_error:
                message = f"Not submitted. Draft saved. {judgment.summary_error}"
            return _entry_response(
                request,
                db,
                user,
                site,
                definition,
                submission,
                banner=(message, "error"),
                status_code=422,
                judgment=judgment,
            )
        save_draft(
            db,
            user=user,
            site=site,
            definition=definition,
            submission=submission,
            values=values,
            reasons=reasons,
        )
        _commit(db)
    except LogError as exc:
        db.rollback()
        return _http_error(request, exc)
    except SchemaError:
        db.rollback()
        return render(
            request,
            "error.html",
            status_code=500,
            message="This log template cannot be saved. Ask an administrator to check the form definition.",
        )
    except RecordImmutableError:
        db.rollback()
        return render(
            request,
            "error.html",
            status_code=403,
            message="This log is locked.",
        )
    return RedirectResponse(
        f"/sites/{site.id}/entries/{submission.id}?notice=saved",
        status_code=303,
    )


@router.post("/sites/{site_id}/entries/{entry_id}/fields/{field_key}/check")
def check_field(
    site_id: int,
    entry_id: int,
    field_key: str,
    request: Request,
    form: dict[str, str] = Depends(posted_form),
    user: User = Depends(require_page_user),
    db: Session = Depends(get_db),
):
    """Warn about one field. This does not save the log."""
    if not csrf_matches(request, form.get("csrf_token", "")):
        return _expired(request)
    site = _site_or_error(db, user, site_id)
    submission, definition = _entry_for_site(db, site, entry_id)
    try:
        schema = schema_for(definition)
        if schema.field(field_key) is None:
            raise HTTPException(status_code=404, detail="Field not found")
        if submission.status != STATUS_DRAFT:
            raise LogError("This log is locked.", 403)
        block = writer_block_message(db, user, site, definition, site_today(site))
        if block:
            raise LogError(block, 403)
        values, reasons = split_posted(form)
        judgment = judge(
            schema,
            definition.validation_limits,
            values,
            reasons,
            finalize=False,
            approve_overrides=False,
            actor_user_id=user.id,
            now=utcnow(),
        )
    except LogError as exc:
        return _http_error(request, exc)
    views = views_for_draft(
        schema,
        judgment,
        approve_overrides=user.role == ROLE_SUPERVISOR,
    )
    field = next(item for item in views if item.key == field_key)
    return render(
        request,
        "partials/field.html",
        field=field,
        editable=True,
        site=site,
        entry=submission,
    )
