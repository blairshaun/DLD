from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

app = FastAPI(title="DialysisLogDigitizer")


def get_available_forms() -> list[dict[str, str]]:
    """Return the log forms available in DLD."""
    return [
        {"id": "chlorine", "name": "Chlorine Log"},
        {"id": "machine_disinfection", "name": "Daily Machine Disinfection Log"},
        {"id": "cwp_water", "name": "CWP Daily Water Log"},
    ]


@app.get("/", response_class=HTMLResponse)
def home():
    forms = get_available_forms()

    form_links = "".join(
        f'<li><a href="/forms/{form["id"]}">{form["name"]}</a></li>'
        for form in forms
    )

    return f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>DialysisLogDigitizer</title>
    </head>
    <body>
        <h1>DialysisLogDigitizer</h1>
        <h2>Select a log form</h2>
        <ul>
            {form_links}
        </ul>
    </body>
    </html>
    """


@app.get("/forms/{form_id}", response_class=HTMLResponse)
def open_form(form_id: str):
    forms = get_available_forms()

    selected_form = next(
        (form for form in forms if form["id"] == form_id),
        None,
    )

    if selected_form is None:
        raise HTTPException(status_code=404, detail="Form not found")

    return f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{selected_form["name"]}</title>
    </head>
    <body>
        <h1>{selected_form["name"]}</h1>
        <p>This digital form is not yet implemented.</p>
        <a href="/">Back to available forms</a>
    </body>
    </html>
    """