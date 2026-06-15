# 2 · Current State

**As of:** end of Phase 6 (Docker + deployment). The MVP is feature-complete and
runs end-to-end.

## Build phases

| Phase | Scope                           | Status      |
|-------|---------------------------------|-------------|
| 1     | Architecture + folder structure | ✅ complete |
| 2     | Backend implementation          | ✅ complete |
| 3     | Sandbox implementation          | ✅ complete |
| 4     | Agent workflow (LangGraph)      | ✅ complete |
| 5     | Frontend                        | ✅ complete |
| 6     | Docker + deployment             | ✅ complete |

## What works

- **API + worker** boot via the DI `Container`. SQLite schema auto-creates on
  startup. Background worker consumes the in-memory queue and runs jobs.
- **Job lifecycle:** create job → queued → cloned → detected → baseline test →
  analyze → plan → patch → critic → retest loop → report. Persisted to DB and
  streamed live over SSE.
- **Sandbox:** `DockerSandboxManager` creates locked-down containers (CPU/mem/
  PIDs limits, `--network none`, non-root, `cap_drop ALL`), clones, installs,
  runs tests, applies/reverts patches, collects logs, and reaps orphans.
- **Agent:** full LangGraph state machine with 6 LLM roles. Budget enforcement
  (tokens + USD) per job. Works offline with a stub LLM and with real providers.
- **Frontend:** dashboard (submit job, list jobs, health) + job detail page with
  live step timeline, logs, test executions, patches/diffs, report, PR summary.
- **Containerization:** `backend/Dockerfile`, `frontend/Dockerfile` (Next
  standalone), root `docker-compose.yml`, `Makefile`.

## Verified

- Backend wheel builds cleanly (`pip wheel .`).
- `docker compose config` validates.
- Frontend production build succeeds (Next 16 standalone).
- Backend test suite covers: security (URL validation), env detection, test
  parsers, patch utilities, LLM budget/JSON, full agent graph (fake sandbox +
  scripted LLM), and API integration.

## Known limitations / caveats

- **Docker required for real jobs.** Without a running Docker daemon, jobs fail
  fast with a `SandboxError` (the API still runs; this is intentional graceful
  degradation). The API integration test tolerates this.
- **Offline stub LLM** produces schema-valid but non-functional patches. You
  need a real key (e.g. `GEMINI_API_KEY`) for meaningful fixes.
- **API container runs as root** so it can access the mounted Docker socket
  (Docker-out-of-Docker). Fine for local dev; harden for production (socket
  proxy / rootless) — see `docs/DEPLOYMENT.md`.
- **Sandbox images must be built first** (`make sandbox-images`) before the API
  can launch sandboxes — they are not auto-pulled.
- **In-memory queue** means jobs are lost on restart and don't scale across
  processes. The `JobQueue` interface is Redis-ready but Redis isn't wired yet.
- **Language support** is Python + Node.js only.
- **Evaluation service** is minimal (pass/fail + basic metrics); no benchmark
  harness yet.

## Git state

- Repo is initialized (`git` on branch `main`) but **has no commits yet** — all
  files are currently untracked. Recommended first action for the next session:
  make an initial commit (see `NEXT-STEPS.md`).
- No remote configured.

## Environment notes

- A local Python venv exists at `backend/.venv` (used during development).
- `frontend/node_modules` is installed.
- `backend/data/` holds the local SQLite DB (gitignored).
- There is no root `.env` yet — copy `.env.example` to `.env` to configure.
