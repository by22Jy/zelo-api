# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Zelo API is a salon/barbershop scheduling API built with **FastAPI** (Python 3.13+), **SQLAlchemy 2.0**, **PostgreSQL 15+**, and **Redis**. It handles public appointment booking, professional management, services, work schedules, and custom breaks.

## Common Commands

### Development
```bash
uvicorn app.main:app --reload     # Start dev server
make setup                        # Full setup: Docker + migrations
docker compose up -d              # Start PostgreSQL (dev:5432, test:5433) + Redis
```

### Testing
```bash
pytest -v                                           # All tests
pytest tests/unit/ -v                               # Unit tests only (fast, no DB)
pytest tests/integration/ -v                        # Integration tests (with DB)
pytest tests/integration/test_appointments.py -v    # Single file
pytest tests/ -k "appointment" -v                   # Pattern match
pytest --cov=app --cov-report=term                  # With coverage report
```

Tests require the test PostgreSQL container running on port 5433. Each test runs in a transaction that rolls back, so no data persists between tests.

### Linting (ruff)
```bash
uv run ruff check .          # Lint
uv run ruff format --check . # Check formatting
uv run ruff format .         # Auto-format
```

CI runs both `ruff check` and `ruff format --check` — code must pass both.

### Database Migrations (Alembic)
```bash
alembic upgrade head                              # Apply all migrations
alembic revision --autogenerate -m "description"  # Generate migration from model changes
alembic downgrade -1                              # Revert last migration
```

Dev database uses `.env`, test database uses `.env.test` for the connection URL.

### Dependencies (uv)
```bash
uv sync --frozen          # Install from lockfile
uv add <package>          # Add production dependency
uv add --dev <package>    # Add dev dependency
```

## Architecture

**Layered architecture** with strict separation:

```
endpoints/ (API layer) → services/ (business logic) → models/ (SQLAlchemy ORM) → PostgreSQL
```

Cross-cutting: `schemas/` (Pydantic validation), `dependencies/` (FastAPI DI), `core/` (config, security, cache, exceptions).

### Key patterns
- **Thin controllers**: Endpoints delegate all logic to services. One service file per domain entity.
- **Dependency injection**: `get_db` provides DB sessions; `get_current_professional` provides auth.
- **Custom exceptions**: All inherit from `SalonAPIException` in `app/core/exceptions.py`, handled centrally in `app/core/error_handlers.py`.
- **Dual cache**: Redis in production (`REDIS_URL` set), in-memory fallback when empty.
- **Rate limiting**: SlowAPI middleware, per-endpoint limits (e.g., `@limiter.limit("5/minute")`).
- **Auth**: JWT tokens (access via cookie `access_token` or `Authorization: Bearer` header). Roles: OWNER > ADMIN > PROFESSIONAL.

### File organization
- `app/api/v1/endpoints/` — one file per resource (appointments, professionals, services, etc.)
- `app/api/v1/router.py` — aggregates all endpoint routers under `/api/v1`
- `app/models/` — one SQLAlchemy model per table
- `app/schemas/` — Pydantic schemas (Create, Update, Response variants)
- `app/services/` — business logic, one per domain entity
- `app/core/config.py` — Pydantic Settings, reads from `.env`

### Public vs Private endpoints
- **Public** (no auth): `GET /health`, `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `/api/v1/public/salon/{slug}/*`
- **Private**: Everything else requires JWT authentication

## Ruff Configuration

Target: Python 3.13. Line length: 120. Rules: E, F, I (ignoring E501).

## Test Fixtures (tests/conftest.py)

- `test_db` — clean DB session per test (transaction rollback strategy)
- `client` — FastAPI TestClient with DB override
- `auth_with_work_schedule` — registered salon owner with Mon-Fri 08:00-18:00 work schedule, returns dict with `token`, `headers`, `professional_id`, `salon_id`, `salon_slug`
- `create_recurring_break` / `create_ponctual_break` / `create_appointment_helper` — factory fixtures

## Language

The codebase, comments, and documentation are in **Brazilian Portuguese**. Variable names and code identifiers are in English.
