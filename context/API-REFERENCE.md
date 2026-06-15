# 6 · API Reference

Base URL (local): `http://localhost:8000`. Interactive docs: `/docs` (Swagger)
and `/redoc`. CORS is open in `local` env.

Routers live in `backend/app/api/routes/`. Schemas in `backend/app/schemas/`.

## Health

### `GET /health`
Liveness + DB healthcheck. Returns service status.

## Jobs

### `POST /jobs` → `202 Accepted`
Create and enqueue a job.

Request (`JobCreate`):
```json
{ "repo_url": "https://github.com/owner/repo", "max_retries": 5 }
```
- `repo_url` is validated against `REPO_ALLOWED_HOSTS` (default `github.com`),
  must have no embedded credentials.
- `max_retries` is optional (falls back to `MAX_RETRIES`).

Response (`JobCreatedOut`): the created job (id + initial status).

### `GET /jobs?limit=50&offset=0`
Paginated job list. Returns `{ items, total, limit, offset }`.

### `GET /jobs/{job_id}` → `JobDetail`
Full job view: job fields, repository, executions, agent steps, patches, metrics,
and the final report/diff/PR summary when available. `404` if not found.

### `GET /jobs/{job_id}/events`  (Server-Sent Events)
Live event stream for a job. Each event is a `JobEvent` rendered via `.to_sse()`.
The broker replays buffered history on subscribe, then streams new events. Closes
when the client disconnects. Event kinds include status changes, agent steps,
log lines, executions, patches, and the final report. Consumed by the frontend
`useJobStream` hook.

## Executions

### `GET /jobs/{job_id}/executions` → `ExecutionOut[]`
Per-iteration test runs for a job (baseline + each retest), with phase, result,
and test summary.

## Repositories

### `GET /repositories?limit=50&offset=0`
Paginated repository list. Returns `{ items, total, limit, offset }`.

### `GET /repositories/{repository_id}` → `RepositoryOut`
Single repository. `404` if not found.

## Errors

All errors flow through `AppError` handlers (`backend/app/core/errors.py`) and
return a structured body with an error `code`, `message`, and optional `details`,
mapped to the appropriate HTTP status (e.g. `404` NotFound, `400` validation).

## Enums (shared vocabulary)

Defined in `backend/app/schemas/enums.py` and mirrored in
`frontend/src/lib/types.ts`:
`JobStatus`, `ExecutionPhase`, `ExecutionResult`, `AgentStepType`,
`AgentStepStatus`, `AgentRole`, `PatchStatus`, `Language`, `MetricScope`.
`TERMINAL_STATUSES` (frontend) marks which job statuses are final.
