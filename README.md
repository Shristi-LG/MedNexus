# MedNexus

Hospital management system for admins, doctors and patients: a Flask REST API backed by
PostgreSQL, with a Vue 3 single-page frontend.

> v2 rebuild in progress. Done: Milestone 1 (app factory, service layer, PostgreSQL with
> Alembic, Docker Compose), Milestone 2 (record-level access control, audit logging,
> refresh tokens, soft delete) and Milestone 3 (structured medical records, slot-based
> booking with database constraints, validated `/api/v1` with OpenAPI docs).

## Run with Docker

```bash
cp .env.example .env          # optional: every value has a development default
docker compose up --build
```

| Service | URL |
| --- | --- |
| API health | http://localhost:8000/api/v1/health |
| API docs (Swagger UI) | http://localhost:8000/api/docs |
| Mailpit inbox | http://localhost:8025 |

On start the API container applies migrations (`flask db upgrade`) and seeds the
departments and the first admin from `FIRST_ADMIN_*`. Set `SEED_DEMO=1` to also create
`doctor@mednexus.local` (with a week of availability) and `patient@mednexus.local`
(password `Demo-Password-123`).

Frontend:

```bash
cd frontend && npm ci && npm run dev   # http://localhost:5173
```

The dev server proxies `/api` to the API on port 8000. For another API location, build
with `VITE_API_BASE=https://api.example.com/api/v1 npm run build`.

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
│   ├── api/             /api/v1 blueprints (flask-smorest): auth, directory, appointments,
│   │                    patients, doctors, admin; plus system (health)
│   ├── policies/        record-level access rules
│   └── schemas/         Marshmallow request/response schemas (also drive the OpenAPI docs)
├── migrations/          Alembic
├── scripts/seed.py      departments, first admin, demo data
└── tests/
```

## API

All endpoints live under `/api/v1`; the OpenAPI document is at `/api/openapi.json` and
Swagger UI at `/api/docs`. Request bodies and query strings are validated by Marshmallow
schemas that reject unknown fields. Times are ISO 8601 with a time zone and are stored in
UTC.

| Area | Endpoints |
| --- | --- |
| Auth | `POST /auth/signup`, `/auth/login`, `/auth/refresh`, `/auth/logout`; `GET /auth/me` |
| Directory | `GET /departments`, `/departments/{id}/doctors`, `/doctors/{id}`, `/doctors/{id}/slots` |
| Appointments | `POST`/`GET /appointments`; `POST /appointments/{id}/cancel`, `/complete`; `PUT`/`GET /appointments/{id}/record` |
| Patients | `GET`/`PATCH /patients/me`; `GET /patients/{id}/history`; `POST /patients/{id}/history/export`; `GET /exports/{job_id}`, `/exports/{job_id}/download` |
| Doctors | `PATCH /doctors/me`; `GET`/`POST /doctors/me/availability`; `DELETE /doctors/me/availability/{id}` |
| Admin | `GET /admin/stats`, `/admin/users`, `/admin/audit-logs`; `POST /admin/doctors`, `/admin/departments`; `PATCH /admin/users/{id}`, `/admin/departments/{id}`; `POST /admin/users/{id}/blacklist`, `/deactivate` |

Errors always have the shape
`{"error": {"code": "slot_taken", "message": "...", "details": {}}}`; validation errors
are `422 validation_failed` with the messages per field in `details`.

## Scheduling and records

Doctors publish availability blocks (`POST /doctors/me/availability`). Patients see free
slots cut from those blocks at the doctor's slot length (10–60 minutes, 30 by default)
and book one with a visit type (consultation, follow-up, emergency).

Double booking is prevented in the database, not just in code: PostgreSQL exclusion
constraints stop a doctor's or a patient's active appointments from overlapping, and a
doctor's availability blocks from overlapping. Booking locks the availability block, so a
doctor cannot remove it while a booking is in flight; blocks with bookings cannot be
removed at all. Patients can cancel up to 2 hours before the start
(`CANCELLATION_CUTOFF_HOURS`).

The doctor writes a medical record for the visit: a diagnosis, treatment notes and
prescription items (medicine, dosage, frequency, duration, instructions). A visit can
only be completed once it has a record, and the record is locked after completion.
Patients and their treating doctors can export the history as CSV: the export runs as a
job (`202` with a job id), and the file can be downloaded for 24 hours.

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

Clinical reads and writes (`history.view`, `history.export`, `history.download`,
`record.view`, `record.create`/`update`, `appointment.book`/`complete`/`cancel`), user management and failed logins are written to
`audit_logs` with the request id, IP and user agent. Entries are added in the same
transaction as the action, and denied attempts are recorded too. Only field names are
logged, never clinical text. The table is append-only in the database: the app role has
no `UPDATE`/`DELETE`/`TRUNCATE` grant, and a trigger rejects them for every role. Admins
search it at `GET /api/v1/admin/audit-logs` and on the admin dashboard.

Access tokens last 15 minutes. Refresh tokens last 7 days, are rotated on every use
(`POST /api/v1/auth/refresh`), and are revoked on logout. The frontend refreshes an
expired access token once and retries the request. Reusing a rotated token revokes
all of that user's sessions. Login is rate-limited to 5 attempts per minute per IP and
email. Deleting a user deactivates them; their appointments and records are kept.

## Configuration

See [.env.example](.env.example). With `APP_ENV=production` the API refuses to start
while `SECRET_KEY`, `JWT_SECRET_KEY`, `DATABASE_URL` or `FIRST_ADMIN_PASSWORD` are unset.
