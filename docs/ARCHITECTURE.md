# Architecture

AutoFix Agent is a **modular monolith** in the MVP: one FastAPI process hosts
four logical services that communicate through in-process interfaces and a
shared persistence/observability layer. Every boundary is an explicit Python
interface (Protocol/ABC) so a service can be lifted into its own deployable
unit without rewrites.

> Design principles: clean architecture, extensibility, observability,
> security, reliability, local-first, low operating cost.

---

## 1. Layered view

```
┌──────────────────────────────────────────────────────────────────┐
│ Interface layer       FastAPI routes · SSE streams · Pydantic DTOs │
├──────────────────────────────────────────────────────────────────┤
│ Application layer     Services: JobOrchestrator, RepoManager,      │
│                       ExecutionRunner, EvaluationService           │
├──────────────────────────────────────────────────────────────────┤
│ Domain layer          Agent workflow (LangGraph), Sandbox domain,  │
│                       Evaluation domain, value objects             │
├──────────────────────────────────────────────────────────────────┤
│ Infrastructure layer  DB repositories, Docker client, LLM clients, │
│                       queue backend, tracer/metrics exporters      │
└──────────────────────────────────────────────────────────────────┘
```

Dependencies always point **downward**. The domain layer never imports FastAPI
or the Docker SDK directly — it depends on interfaces that infrastructure
implements (dependency inversion). This keeps the agent logic unit-testable
without a running container or a live model.

---

## 2. The four services

### 2.1 API Service
**Responsibilities:** job creation, job status tracking, repository management,
execution orchestration.

- Exposes REST endpoints (`/jobs`, `/repositories`, `/executions`) and an SSE
  stream (`/jobs/{id}/events`) the frontend subscribes to.
- Validates and normalizes the incoming GitHub URL (host allowlist, size cap).
- Creates a `Job` row, enqueues work, and returns immediately (`202 Accepted`).
- Owns no business logic beyond orchestration; delegates to application
  services.

### 2.2 Agent Service
**Responsibilities:** failure analysis, planning, patch generation, retry
management.

- Implemented as a **LangGraph** state machine (see §4) operating on a typed
  `AgentState`.
- Hosts the multi-agent roles (Planner, Debug, Patch, Critic, Retry Planner)
  behind a uniform `AgentRole` interface — initially one model, swappable per
  role via config.
- Talks to the Sandbox Service to run tests / apply patches and to the
  Evaluation Service to decide pass/fail.

### 2.3 Sandbox Service
**Responsibilities:** repository cloning, dependency installation, test
execution, log collection, patch application.

- `SandboxManager` wraps the Docker SDK with strict resource/timeout/network
  controls (see §6 and `docs/` Phase 3).
- Methods: `createSandbox()`, `runTests()`, `applyPatch()`, `collectLogs()`,
  `destroySandbox()`.
- Disposable, single-use containers; guaranteed cleanup via context managers
  and a reaper for orphans.

### 2.4 Evaluation Service
**Responsibilities:** success metrics, pass/fail determination, benchmark
statistics.

- Parses normalized test results into pass/fail counts and a job verdict.
- Computes per-iteration deltas (newly passing / newly failing / regressions).
- Aggregates benchmark statistics (resolve rate, mean retries, mean cost) for
  the dashboard and future SWE-bench-style runs.

---

## 3. Request / data flow

```
POST /jobs {repo_url}
   → API: validate URL, create Job(PENDING), enqueue JobTask, return 202
   → Queue → Worker picks up JobTask
   → JobOrchestrator: create Repository + Execution rows
   → AgentGraph.run(AgentState):
        intake → analysis → env detect → deps install →
        baseline test → failure extract → root cause →
        plan → patch gen → critic → apply → retest →
        success? ── yes ─→ report (diff + PR summary)
                 └─ no ──→ retry planner → (loop, bounded by MAX_RETRIES)
   → each node: persist AgentStep + Metrics, emit SSE event
   → Evaluation: final verdict + stats
   → Job(SUCCEEDED|FAILED|EXHAUSTED), artifacts stored
Frontend subscribes to /jobs/{id}/events for live updates.
```

---

## 4. Agent workflow (LangGraph)

State machine nodes and the retry loop:

```
                ┌────────────────────┐
                │  Repository Intake │
                └─────────┬──────────┘
                ┌─────────▼──────────┐
                │ Repository Analysis│
                └─────────┬──────────┘
                ┌─────────▼──────────┐
                │ Environment Detect │  package.json / requirements.txt /
                └─────────┬──────────┘  pyproject.toml / poetry.lock
                ┌─────────▼──────────┐
                │ Dependency Install │
                └─────────┬──────────┘
                ┌─────────▼──────────┐
                │  Baseline Test Run │
                └─────────┬──────────┘
                ┌─────────▼──────────┐
                │ Failure Extraction │  (LLM: Failure Summarizer)
                └─────────┬──────────┘
        ┌──────▶┌─────────▼──────────┐
        │       │ Root Cause Analysis│  (LLM: Root Cause Analyzer)
        │       └─────────┬──────────┘
        │       ┌─────────▼──────────┐
        │       │    Fix Planning    │  (LLM: Retry/Planner)
        │       └─────────┬──────────┘
        │       ┌─────────▼──────────┐
        │       │  Patch Generation  │  (LLM: Patch Generator)
        │       └─────────┬──────────┘
        │       ┌─────────▼──────────┐
        │       │  Patch Validation  │  (LLM: Patch Critic) + static checks
        │       └─────────┬──────────┘
        │       ┌─────────▼──────────┐
        │       │       Retest       │  (Sandbox.runTests)
        │       └─────────┬──────────┘
        │       ┌─────────▼──────────┐
        │       │      Success?      │
        │       └────┬──────────┬────┘
        │      no    │          │ yes
        │   ┌────────▼───────┐  └──▶┌──────────────────┐
        └───┤ Retry Planner  │      │ Generate Report  │→ END
            │ (bounded loop) │      │ (diff + PR text) │
            └────────────────┘      └──────────────────┘
```

**State** (`AgentState`, a Pydantic model) carries: repo metadata, detected
environment, dependency logs, structured failures, root-cause hypotheses, the
current plan, candidate patches, critic verdicts, test results per iteration,
retry counter, token/cost accumulators, and the final report. Nodes are pure
functions `AgentState -> AgentState`; side effects (Docker, LLM, DB) are reached
through injected interfaces.

---

## 5. Multi-agent design

Even though the MVP may drive every role with one model, the roles are distinct
interfaces so they can later use specialized models or run concurrently:

| Role          | Interface method                              | LLM feature            |
|---------------|-----------------------------------------------|------------------------|
| Planner       | `plan(state) -> FixPlan`                       | Fix Planning           |
| Debug         | `analyze(failures) -> list[RootCause]`         | Root Cause Analyzer    |
| Patch         | `generate(plan, context) -> list[Patch]`       | Patch Generator        |
| Critic        | `review(patch, context) -> CriticVerdict`      | Patch Critic           |
| Retry Planner | `next_strategy(history) -> RetryDecision`      | Retry Planner          |

A `Failure Summarizer` utility (also LLM-backed) sits in Failure Extraction and
turns raw logs into a `StructuredFailure[]`.

All roles share an `LLMClient` abstraction with a provider **router**
(OpenRouter / Gemini / OpenAI / Anthropic). The router enforces per-job token
and cost ceilings and records usage to `Metrics`.

---

## 6. Sandboxing & security

| Threat                   | Control                                                       |
|--------------------------|--------------------------------------------------------------|
| Arbitrary host execution | All repo code runs only inside disposable Docker containers   |
| Container escape         | Non-root user, dropped capabilities, no host mounts (rw), `--pids-limit`, read-only root fs where possible, seccomp default |
| Network abuse            | `--network none` during test/patch; bridge only for install   |
| Infinite loops           | Per-step + per-test wall-clock timeouts; `MAX_RETRIES`        |
| Excessive tokens/cost    | `MAX_TOKENS_PER_JOB`, `MAX_USD_PER_JOB` enforced in LLM router|
| Excessive runtime        | Job-level deadline; orphan-container reaper                   |
| Malicious URLs           | Host allowlist, size cap, clone timeout, no submodules by default |

The host never executes untrusted code; it only orchestrates Docker.

---

## 7. Persistence & queue abstractions

- **Database:** SQLite (`aiosqlite`) behind a `Repository` pattern. Each table
  has a `*Repository` interface with a SQL implementation; switching to
  PostgreSQL (`asyncpg`) is a config + driver change, not a code rewrite.
- **Queue:** `JobQueue` interface with an in-memory `asyncio.Queue` backend for
  the MVP and a Redis backend stub for horizontal scale.

See [`SCHEMA.md`](SCHEMA.md) for the data model.

---

## 8. Observability

Cross-cutting and always-on:

- **Structured logging** (JSON) with request/job/execution correlation IDs.
- **Execution traces** — every LangGraph node emits a span with timing.
- **Agent step tracking** — each node persists an `AgentStep` (inputs summary,
  output summary, tokens, cost, duration, status).
- **Runtime metrics** — durations, container stats, queue depth.
- **Cost tracking** — token + USD per role, per iteration, per job.
- **Retry history** — every iteration's strategy and outcome is recorded.

---

## 9. Why a modular monolith first

- **Low operating cost & local-first:** one process, SQLite, in-memory queue —
  runs on a laptop with a free Gemini key.
- **Extensible:** explicit interfaces mean services split out cleanly when
  scale demands (extract Sandbox to a runner pool, Agent to workers, swap the
  queue to Redis, DB to Postgres).
- **Reliable & observable from day one:** shared tracing/metrics and bounded
  guardrails are built into the core, not bolted on.
