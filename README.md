# MedNexus

Hospital management system for admins, doctors and patients: a Flask REST API backed by
PostgreSQL, with a Vue 3 single-page frontend.

> v2 rebuild in progress. Milestone 1 (foundations) moves the backend to an app factory
> with blueprints and a service layer, PostgreSQL with Alembic migrations, and Docker
> Compose. The API still serves the v1 paths under `/api` so the current frontend keeps
> working; `/api/v1` arrives in Milestone 3.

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

## Configuration

See [.env.example](.env.example). With `APP_ENV=production` the API refuses to start
while `SECRET_KEY`, `JWT_SECRET_KEY`, `DATABASE_URL` or `FIRST_ADMIN_PASSWORD` are unset.
