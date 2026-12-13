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
