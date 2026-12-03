# MedNexus

Hospital management system for admins, doctors and patients: a Flask REST API backed by
PostgreSQL, with a Vue 3 single-page frontend.

> v2 rebuild in progress. Done: Milestone 1 (app factory, service layer, PostgreSQL with
> Alembic, Docker Compose) and Milestone 2 (record-level access control, audit logging,
> refresh tokens, soft delete). The API still serves the v1 paths under `/api` so the
> current frontend keeps working; `/api/v1` arrives in Milestone 3.

## Run with Docker

```bash
cp .env.example .env          # optional: every value has a development default
docker compose up --build
```

| Service | URL |
| --- | --- |
| API health | http://localhost:8000/api/v1/health |
| Mailpit inbox | http://localhost:8025 |

On start the API container applies migrations (`flask db upgrade`) and seeds the
departments and the first admin from `FIRST_ADMIN_*`. Set `SEED_DEMO=1` to also create
`doctor@mednexus.local` and `patient@mednexus.local` (password `Demo-Password-123`).

Frontend:

```bash
cd frontend && npm ci && npm run dev   # http://localhost:5173
```

## Develop without Docker (dev container / Codespaces)

The dev container already runs PostgreSQL 16, Redis 7 and Mailpit and sets
`DATABASE_URL`, `TEST_DATABASE_URL` and `REDIS_URL`.

```bash
cd backend
pip install -e ".[dev]"
flask --app wsgi db upgrade          # apply migrations
flask --app wsgi seed --demo         # departments, first admin, demo accounts
flask --app wsgi run --port 8000 --debug
```

Checks:

```bash
cd backend
pytest                               # runs against TEST_DATABASE_URL (real PostgreSQL)
ruff check . && ruff format --check .
flask --app wsgi db check            # models and migrations agree
```

After changing a model: `flask --app wsgi db migrate -m "describe the change"`, then
review the generated file in `backend/migrations/versions/`.

## Backend layout

```
backend/
├── app/
│   ├── __init__.py      create_app() factory
│   ├── config.py        settings per APP_ENV, from environment variables
│   ├── extensions.py    db, migrate, jwt, cors, redis
│   ├── errors.py        error classes and JSON error handlers
│   ├── security.py      password hashing, JWT user loading, @roles_required
│   ├── models/          SQLAlchemy models
│   ├── services/        business rules; views call one service function each
│   ├── api/             blueprints: auth, directory, appointments, patients, doctors, admin, system
│   └── schemas/         response serialisers (Marshmallow from Milestone 3)
├── migrations/          Alembic
├── scripts/seed.py      departments, first admin, demo data
└── tests/
```

Errors always have the shape
`{"error": {"code": "slot_taken", "message": "...", "details": {}}}`.

## Access control and audit logging

Every request passes three gates: a valid token whose user is still active and not
blacklisted (checked on every request, so disabling an account takes effect immediately),
a role check (`@roles_required`), and a record-level policy in `app/policies/` called from
the service layer:

| Policy | Allows |
| --- | --- |
| `can_view_patient` | the patient, or a doctor with a non-cancelled appointment with them |
| `can_edit_appointment` | the appointment's doctor, while it is still booked |
| `can_cancel` | the appointment's patient, while booked and at least 2 hours before it starts |

Admins run the hospital but never read clinical notes: they see counts and schedules,
not diagnoses.

Clinical reads and writes (`history.view`, `history.export`, `record.update`,
`appointment.complete`/`cancel`), user management and failed logins are written to
`audit_logs` with the request id, IP and user agent. Entries are added in the same
transaction as the action, and denied attempts are recorded too. Only field names are
logged, never clinical text. The table is append-only in the database: the app role has
no `UPDATE`/`DELETE`/`TRUNCATE` grant, and a trigger rejects them for every role. Admins
search it at `GET /api/admin/audit-logs` and on the admin dashboard.

Access tokens last 15 minutes. Refresh tokens last 7 days, are rotated on every use
(`POST /api/auth/refresh`), and are revoked on logout. Reusing a rotated token revokes
all of that user's sessions. Login is rate-limited to 5 attempts per minute per IP and
email. Deleting a user deactivates them; their appointments and records are kept.

## Configuration

See [.env.example](.env.example). With `APP_ENV=production` the API refuses to start
while `SECRET_KEY`, `JWT_SECRET_KEY`, `DATABASE_URL` or `FIRST_ADMIN_PASSWORD` are unset.
