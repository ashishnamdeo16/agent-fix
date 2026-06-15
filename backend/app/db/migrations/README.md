# Migrations

For the **MVP**, tables are created from ORM metadata via `Database.create_all()`
on startup (see `app/db/base.py`). This keeps local development frictionless and
matches the DDL documented in `docs/SCHEMA.md`.

For **production**, generate Alembic migrations here:

```bash
cd backend
alembic init app/db/migrations         # one-time scaffold
alembic revision --autogenerate -m "init"
alembic upgrade head
```

Switching to PostgreSQL only requires changing `DATABASE_URL` to an `asyncpg`
URL; the models and repositories are backend-agnostic.
