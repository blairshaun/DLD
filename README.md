# Dialysis Log Digitizer

DLD turns paper dialysis and water logs into checked digital forms.

## Run it locally

From the project folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
python -m dld.seed
uvicorn dld.main:app --reload --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 and sign in.

| Username | Password | Role |
| --- | --- | --- |
| tech | tech-demo-1 | Technician |
| supervisor | supervisor-demo-1 | Supervisor |
| admin | admin-demo-1 | Administrator |

## Try a log

1. Sign in as `tech` / `tech-demo-1`.
2. Open **Demo Clinic**.
3. Choose **Chlorine Log**. Keep today's date and choose **Open draft**.
4. Enter Total Chlorine `0.05` and a sample point. Choose **Save draft**.
5. Go back to the clinic and open that draft. The numbers are still there.
6. Change Total Chlorine to `0.1`. The page says it is over the limit and flagged for review. Submit stays blocked until you add a reason or lower the number.
7. Set it back to `0.05` and choose **Submit**. The log locks.
8. Sign out. Sign in as `supervisor` / `supervisor-demo-1`. Open Demo Clinic. The submitted log is in the list. Open it. The readings are there and cannot be edited.

Machine disinfection (also called the Machine Maintenance Log) asks you to pick **Station 1**. It does not check training. Chlorine and the CWP Daily Water Log do. The demo accounts already have current training.

The fields are placeholders. The real paper logs will replace the JSON files in `src/dld/form_templates/`. Run `python -m dld.seed` again after that. The entry screen reads those templates. It does not have a separate layout for each form.

If you seeded this database before the placeholders were added, run `python -m dld.seed` once more. That fills empty templates and does not duplicate accounts.

The database file is `dld.db` in this folder. It is only for your machine.

## Tests

```bash
pytest
```

## Settings

| Setting | Default | What it does |
| --- | --- | --- |
| `DLD_DATABASE_URL` | `sqlite:///./dld.db` | Local database. For PostgreSQL, install `pip install -e ".[postgres]"` and set this to your database URL. |
| `DLD_SESSION_SECURE` | `false` | Set `true` when the site is served over HTTPS. |
| `DLD_SESSION_IDLE_MINUTES` | `30` | Sign-in ends after this many idle minutes. |
| `DLD_LOCKOUT_THRESHOLD` | `5` | Failed sign-ins before the account locks. |
| `DLD_LOCKOUT_MINUTES` | `15` | How long the lock lasts. |
