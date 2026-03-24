Team Task Manager API
======================

FastAPI + SQLModel + Celery backend for team task management with role-based access, JWT auth with refresh/JTI revocation, email notifications, audit logging, and observability.

Features
--------
- JWT auth with access/refresh tokens, JTI persistence, and revocation.
- Roles: admin, manager, member; scoped endpoints and permissions.
- Tasks: create, assign/unassign, status updates with audit logs and background jobs.
- Background jobs via Celery: audit log entries, assignment emails, daily digest, revoked token cleanup; Flower dashboard.
- Rate limiting backed by Redis; health and metrics endpoints.
- Structured logging with request IDs; Docker Compose stack with Postgres and Redis.

Tech Stack
----------
- FastAPI, SQLModel, Async SQLAlchemy
- PostgreSQL, Redis
- Celery, Flower
- Structlog, FastAPI-Limiter
- Alembic migrations
- Docker & Docker Compose
- Python >= 3.14

Quick Start (Docker Compose)
----------------------------
Prerequisites: Docker and Docker Compose.

1) Copy env file and fill secrets:
   ```bash
   cp .env.example .env
   ```
2) Build and run:
   ```bash
   docker compose up --build
   ```
3) Services:
   - API: http://localhost:5000
   - Docs: http://localhost:5000/docs (or /redoc)
   - Flower: http://localhost:5555

Environment Variables
---------------------
Set these in `.env` (see `.env.example`):
- `DATABASE_URL` (e.g., `postgresql+asyncpg://postgres:postgres@db:5432/taskdb`)
- `REDIS_URL` (e.g., `redis://redis:6379/0`)
- `RATE_LIMIT_REDIS_URL` (optional; defaults to Redis URL)
- `JWT_SECRET_ACCESS`, `JWT_SECRET_REFRESH`, `JWT_ALGORITHM` (HS256)
- `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS`
- `SMTP_EMAIL`, `SMTP_PASSWORD`, `SMTP_SERVER`, `SMTP_PORT` (emails/digests)
- `LOG_LEVEL`, `LOGGING_PATH`, `LOGGING_FILE_NAME`
- `PROJECT_NAME`, `VERSION`, `DESCRIPTION`, `ENVIRONMENT`, `DEBUG`
- `BACKEND_CORS_ORIGINS` (comma-separated list)

Local Development (without Docker)
----------------------------------
1) Python env and deps (uv or venv + pip):
   ```bash
   uv sync
   # or
   python -m venv .venv && source .venv/bin/activate
   pip install -e .
   ```
2) Copy and edit env:
   ```bash
   cp .env.example .env
   ```
3) Run migrations:
   ```bash
   alembic upgrade head
   ```
4) Start API:
   ```bash
   uvicorn src.main:app --reload --host 0.0.0.0 --port 5000
   ```
5) Start Celery worker and beat (separate shells):
   ```bash
   celery -A src.worker.celery_app worker -l info
   celery -A src.worker.celery_app beat -l info
   ```

Running Tests
-------------
```bash
pytest
```

API Usage
---------
- Docs: `/docs` (Swagger) and `/redoc`.
- Auth flow: register → login → use bearer access token → refresh → logout. Auth endpoints are rate-limited.
- Roles: member/manager/admin enforced via dependencies.
- Users: delete users (manager/admin), assign roles (manager/admin, with admin-only elevation restrictions).
- Tasks: create/list/update/assign/unassign/delete with role checks; members can only update their assigned tasks and not set restricted statuses.
- Jobs: `GET /jobs/{job_id}` (manager/admin) to check Celery task status.
- System: `/system/health` (health), `/system/metrics` (admin-only metrics).

Background Jobs
---------------
- Audit log entries on task status changes.
- Task assignment emails per assignee.
- Daily task digest email.
- Revoked token cleanup.

Rate Limiting & Observability
-----------------------------
- Rate limiting uses Redis (FastAPI-Limiter); Redis must be reachable at startup.
- Structured logs with request IDs; logs written under `/app/logs` (mounted to `./logs` in Compose).
- Health: `/system/health`; Metrics: `/system/metrics` (admin).

Security Notes
--------------
- Do not commit real secrets; replace placeholders in `.env`.
- Registration is open; plan an admin bootstrap flow for production.
- Ensure Redis persistence and DB backups in production deployments.

Project Structure (high level)
------------------------------
```
src/
  api/v1/        # Auth, users, tasks, jobs, system routers
  api/dependencies.py
  core/          # config, security, logging, rate limiting
  db/            # session
  models/        # SQLModel models (user, task, token, audit, task_assignment)
  schemas/       # Pydantic schemas
  utils/         # email, password helpers
  worker/        # Celery app, tasks, email templates
alembic/         # migrations
tests/           # pytest suites
docker-compose.yml, Dockerfile
```

License
-------
This project is licensed under the GNU General Public License v3.0 (GPL-3.0).
