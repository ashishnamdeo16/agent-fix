# 3 · Codebase Map

A file-by-file tour. Paths are relative to the repo root
(`/Users/ashishnamdeo/Downloads/agent-fix`).

## Top level

```
README.md              # Project README + quickstart
.env.example           # All config knobs, documented
docker-compose.yml     # api + frontend + (build-only) sandbox image services
Makefile               # Dev ergonomics: make help
docs/                  # Design docs (architecture, schema, deployment, roadmap)
context/               # THIS handoff pack
backend/               # Python API + agent + sandbox
frontend/              # Next.js dashboard
sandbox-images/        # Dockerfiles for the disposable execution sandboxes
scripts/               # dev_backend.sh, dev_frontend.sh
```

## Backend (`backend/`)

```
pyproject.toml         # deps + ruff/mypy/pytest config. Extras: [postgres],[redis],[dev]
Dockerfile             # slim py3.12 image; pip install .; runs uvicorn
README.md              # backend-specific readme (also used as package readme)
```

### `backend/app/` — composition + entrypoint

- `main.py` — FastAPI app factory; `lifespan` wires `Container` startup/shutdown;
  registers CORS, error handlers, and all routers.
- `container.py` — **the DI composition root.** Instantiates Settings, Database,
  UnitOfWorkFactory, EventBroker, JobQueue, RepositoryManager, the
  `LangGraphJobRunner`, JobOrchestrator, and the Worker. `startup()` creates the
  DB schema, reaps orphan sandboxes, and starts the worker.

### `backend/app/core/` — cross-cutting primitives

- `config.py` — `Settings` (pydantic-settings). **All tunables live here.**
- `errors.py` — `AppError` hierarchy + FastAPI exception handlers.
- `logging.py` — structlog setup (JSON or console), contextvar binding.
- `security.py` — `validate_and_parse_repo_url` (host allowlist, no creds, parse).
- `utils.py` — `new_id`, `utc_now`, `now_iso`, `truncate`.

### `backend/app/schemas/` — Pydantic DTOs (API contract)

- `enums.py` — `JobStatus`, `ExecutionPhase`, `ExecutionResult`, `AgentStepType`,
  `AgentStepStatus`, `AgentRole`, `PatchStatus`, `Language`, `MetricScope`.
- `jobs.py`, `repositories.py`, `executions.py`, `steps.py`, `patches.py`,
  `common.py` — request/response models.
- `events.py` — `JobEvent` SSE envelope (`.to_sse()`).

### `backend/app/models/` — SQLAlchemy ORM

- `base.py` — declarative `Base`. `registry.py` — imports all models.
- `repository.py`, `job.py`, `execution.py`, `agent_step.py`, `patch.py`,
  `metric.py` — tables (see `docs/SCHEMA.md`).

### `backend/app/db/` — persistence

- `base.py` — async engine (aiosqlite), session factory, SQLite pragmas (FK on,
  WAL), `create_all`, `healthcheck`, transactional `session()` context manager.
- `repositories/` — repository pattern. `base.py` = generic `SQLAlchemyRepository`;
  one module per entity; `uow.py` = `UnitOfWork` + `UnitOfWorkFactory`.

### `backend/app/queue/` — job queue

- `base.py` — `JobQueue` ABC + `JobTask` payload.
- `memory.py` — `InMemoryJobQueue` (asyncio). `factory.py` — build from settings.

### `backend/app/observability/`

- `events.py` — in-memory `EventBroker` (SSE pub/sub + replay ring buffer);
  helpers `publish_status`, `publish_report`.
- `tracing.py` — `Timer`, `span`/`aspan` context managers.
- `reporter.py` — `JobReporter`: persists agent steps / executions / patches AND
  publishes matching events.

### `backend/app/services/` — application services

- `repository_manager.py` — validate + persist repositories.
- `job_orchestrator.py` — create/list jobs, build job detail views, enqueue.
- `runner.py` — `JobRunner` protocol + `BootstrapJobRunner` (placeholder; the
  real one is `app/agents/runner.py`).
- `worker.py` — background loop: pull `JobTask`, manage job lifecycle, delegate to
  the `JobRunner`.

### `backend/app/sandbox/` — execution isolation

- `base.py` — `SandboxManager` ABC (the interface every node uses).
- `docker_sandbox.py` — Docker implementation (create/clone/install/test/apply/
  revert/logs/read_files/destroy/reap). Blocking SDK calls run in threads.
- `models.py` — `SandboxConfig`, `SandboxHandle`, `CommandResult`, `TestSummary`,
  `EnvDetection`, `PatchApplyResult`, etc.
- `detect.py` — pure logic: detect language + package manager + commands.
- `test_parsers.py` — parse pytest / jest output into `TestSummary`.
- `patch.py` — git diff stats (unidiff), apply/revert/diff script builders.
- `factory.py` — `build_sandbox_manager(settings)`.

### `backend/app/agents/` — the LangGraph agent (see `AGENT-WORKFLOW.md`)

- `schemas.py` — structured LLM I/O models (`StructuredFailure`, `RootCause`,
  `FixPlan`, `PatchCandidate`, `CriticVerdict`, `RetryDecision`).
- `roles.py` — `RoleSet`: FailureSummarizer, Debugger, Planner, PatchWriter,
  Critic, RetryPlanner. Each builds a prompt, calls the LLM, parses JSON.
- `report.py` — `build_report`: Markdown reasoning report + PR summary (no LLM).
- `runner.py` — `LangGraphJobRunner` (implements `JobRunner`): probes language,
  creates sandbox, builds LLM clients + budget tracker, runs the graph, maps the
  final state to a `JobRunResult`.
- `llm/` — `base.py` (LLMClient protocol, `BudgetTracker`, `BudgetedLLMClient`,
  JSON helpers), `providers.py` (LangChain adapters), `pricing.py` (cost table),
  `router.py` (`LLMRouter`: real provider or stub per role), `stub.py`
  (`StubLLMClient` + `ScriptedLLMClient`).
- `prompts/templates.py` — system + user prompt templates per role.
- `graph/state.py` — `AgentState` (the whole job state).
- `graph/nodes.py` — `GraphDeps` + `GraphNodes` (one async method per node).
- `graph/build.py` — assembles the `StateGraph` (nodes + conditional edges).

### `backend/app/api/` — HTTP layer (see `API-REFERENCE.md`)

- `deps.py` — FastAPI dependency providers (pull components off the Container).
- `routes/health.py`, `routes/jobs.py`, `routes/repositories.py`,
  `routes/executions.py`.

### `backend/tests/`

- `conftest.py` — `test_app` fixture (in-memory SQLite, mocked settings).
- `unit/` — `test_security`, `test_detect`, `test_parsers`, `test_patch`,
  `test_llm`.
- `integration/` — `test_api` (lifecycle), `test_agent_graph` (full loop with
  `FakeSandbox` + `ScriptedLLMClient`).

## Frontend (`frontend/`)

```
package.json           # next 16, react 19, tailwind v4. Scripts: dev/build/start/typecheck
Dockerfile             # multi-stage; Next standalone; runs as non-root
next.config.mjs        # output: "standalone"
src/lib/types.ts       # TS mirrors of backend DTOs + TERMINAL_STATUSES
src/lib/api.ts         # API client (createJob, listJobs, getJob, jobEventsUrl, getHealth)
src/hooks/useJobStream.ts  # SSE subscription hook (live job updates)
src/app/layout.tsx     # root layout + header
src/app/page.tsx       # dashboard: JobForm + JobList + health
src/app/jobs/[id]/page.tsx  # job detail (live)
src/components/         # StatusBadge, Card, JobForm, JobList, StepTimeline,
                       # LogViewer, DiffView, PatchList, Metrics, CopyBlock, Markdown
src/app/globals.css    # Tailwind + dark theme
```

## Sandbox images (`sandbox-images/`)

- `python/Dockerfile` — `python:3.12-slim` + git, virtualenv, pytest,
  pytest-json-report; non-root `appuser`.
- `node/Dockerfile` — `node:22-slim` + git, corepack; non-root `node` user.
- Built as `autofix/sandbox-python:latest` and `autofix/sandbox-node:latest`.
