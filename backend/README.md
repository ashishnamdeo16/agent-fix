# AutoFix Agent — Backend

FastAPI + async SQLAlchemy + in-memory queue + background worker. Phase 2 wires
the full request → queue → worker → runner → persistence/SSE path. The sandbox
(Phase 3) and the LangGraph agent (Phase 4) plug into the `JobRunner` seam.

## Layout

```
app/
  main.py            FastAPI app + lifespan
  container.py       composition root (wires everything)
  core/              config, logging, errors, security, utils
  api/               deps + routes (health, jobs, repositories, executions, SSE)
  schemas/           Pydantic DTOs + enums + SSE event envelope
  models/            SQLAlchemy ORM (6 tables)
  db/                async engine/session + repository abstraction + UoW
  queue/             JobQueue interface + in-memory backend (+ factory)
  observability/     EventBroker (SSE), JobReporter, tracing
  services/          RepositoryManager, JobOrchestrator, Worker, JobRunner
```

## Run locally

```bash
cd backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp ../.env.example ../.env          # optional; safe defaults work for Phase 2
uvicorn app.main:app --reload --port 8000
```

Then:

```bash
curl localhost:8000/health
curl -X POST localhost:8000/jobs -H 'content-type: application/json' \
  -d '{"repo_url":"https://github.com/psf/requests"}'
curl localhost:8000/jobs            # list
curl localhost:8000/jobs/<id>       # detail (steps, executions, patches)
curl -N localhost:8000/jobs/<id>/events   # live SSE stream
```

Interactive docs: http://localhost:8000/docs

## Tests

```bash
cd backend && pytest
```

## Notes

- DB tables are created from ORM metadata on startup (`Database.create_all`);
  Alembic migrations are for production (see `app/db/migrations`).
- Switch to PostgreSQL by setting `DATABASE_URL` to an `asyncpg` URL — no code
  changes. Switch the queue to Redis via `QUEUE_BACKEND=redis` once wired.
