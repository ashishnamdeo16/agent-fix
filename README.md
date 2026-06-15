# AutoFix Agent

> An autonomous software-engineering agent that clones a repository, finds failing tests, reasons about the failures, generates and validates patches inside disposable sandboxes, and iterates until the suite is green — then writes a reasoning report, a Git diff, and a PR summary.

AutoFix Agent is a local-first, free-to-operate demonstration in the spirit of **SWE-bench**, **Devin**, **OpenHands**, and **Cursor Agent**, designed with a clean architecture that could grow into a startup product.

---

## Table of Contents

- [What it does](#what-it-does)
- [System architecture](#system-architecture)
- [Repository layout](#repository-layout)
- [Agent workflow](#agent-workflow)
- [Tech stack](#tech-stack)
- [Documentation](#documentation)
- [Build phases](#build-phases)
- [Quickstart](#quickstart)

---

## What it does

1. Accepts a GitHub repository URL.
2. Clones the repository into an isolated workspace.
3. Detects the project type (Python / Node.js) and failing tests.
4. Analyzes test failures into structured root-cause hypotheses.
5. Generates candidate code fixes with an LLM.
6. Critiques and validates patches before applying them.
7. Applies patches inside a disposable Docker sandbox.
8. Re-runs the test suite.
9. Iterates until tests pass or a configurable retry limit is hit.
10. Produces a detailed reasoning report, a Git diff, and a PR summary.

## System architecture

AutoFix Agent is composed of four logical services that share a common
persistence and observability layer. In the MVP they run inside a single
FastAPI process (modular monolith); the boundaries are drawn so each can be
extracted into its own deployable unit later.

```
                 ┌──────────────────────────────────────────────┐
                 │                Frontend (Next.js)             │
                 │  URL input · live state · logs · patches ·    │
                 │  reasoning · retries · success metrics        │
                 └───────────────────────┬──────────────────────┘
                                         │ REST + SSE
                 ┌───────────────────────▼──────────────────────┐
                 │                  API Service                  │
                 │  job creation · status · repo mgmt · orchestr.│
                 └───────┬───────────────────────────┬──────────┘
                         │                           │
            ┌────────────▼───────────┐   ┌───────────▼───────────┐
            │       Queue (in-mem)   │   │    Repositories (DB)   │
            │  Redis-ready interface │   │ SQLite → Postgres ABS  │
            └────────────┬───────────┘   └───────────▲───────────┘
                         │                           │
            ┌────────────▼───────────────────────────┴──────────┐
            │                  Agent Service                     │
            │  LangGraph state machine · planner · debug ·       │
            │  patch · critic · retry planner                    │
            └───────┬───────────────────────────────┬───────────┘
                    │                               │
       ┌────────────▼───────────┐       ┌───────────▼───────────┐
       │     Sandbox Service    │       │   Evaluation Service   │
       │ Docker create/run/exec │       │ pass/fail · metrics ·  │
       │ patch apply · logs ·   │       │ benchmark statistics   │
       │ resource & timeout cap │       │                        │
       └────────────────────────┘       └────────────────────────┘

         Cross-cutting: Observability (structured logs, traces,
         agent-step tracking, runtime + cost metrics, retry history)
```

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full breakdown.

## Repository layout

```
autofix-agent/
├── README.md                  # this file
├── .env.example               # all configuration, documented
├── .gitignore
├── docker-compose.yml         # Phase 6
├── Makefile                   # Phase 6 — dev ergonomics
├── docs/
│   ├── ARCHITECTURE.md        # services, boundaries, data flow
│   ├── SCHEMA.md              # database schema + ER model
│   ├── DEPLOYMENT.md          # production deployment plan
│   └── ROADMAP.md             # path toward SWE-bench-level perf
├── backend/
│   ├── pyproject.toml         # Python 3.12 deps & tooling
│   ├── app/
│   │   ├── main.py            # FastAPI entrypoint            (Phase 2)
│   │   ├── core/              # config, logging, security, errors
│   │   ├── api/routes/        # HTTP + SSE endpoints          (Phase 2)
│   │   ├── schemas/           # Pydantic request/response DTOs(Phase 2)
│   │   ├── models/            # ORM / persistence models      (Phase 2)
│   │   ├── db/                # engine, session, migrations
│   │   │   └── repositories/  # repository abstraction (SQLite→PG)
│   │   ├── services/          # orchestration / domain services(Phase 2)
│   │   ├── queue/             # in-memory queue, Redis-ready iface
│   │   ├── agents/            # LangGraph workflow             (Phase 4)
│   │   │   ├── graph/         # nodes, edges, state
│   │   │   ├── llm/           # provider clients & router
│   │   │   └── prompts/       # prompt templates
│   │   ├── sandbox/           # Docker SandboxManager          (Phase 3)
│   │   ├── evaluation/        # success metrics & benchmarks
│   │   └── observability/     # tracing, metrics, cost tracking
│   └── tests/                 # unit + integration
├── frontend/                  # Next.js + TS + Tailwind        (Phase 5)
│   └── src/{app,components,lib,hooks,types}
├── sandbox-images/            # Dockerfiles for execution sandboxes
│   ├── python/
│   └── node/
└── scripts/                   # bootstrap / seed / dev helpers
```

## Agent workflow

The agent is a **LangGraph** state machine. Each node is a pure, testable
function of the shared `AgentState`; edges encode the retry loop and the
success exit.

```
Repository Intake → Repository Analysis → Environment Detection →
Dependency Installation → Baseline Test Run → Failure Extraction →
Root Cause Analysis → Fix Planning → Patch Generation →
Patch Validation (Critic) → Retest → Success?
   ├── Yes → Generate Report (diff + PR summary) → END
   └── No  → Retry Planner → (back to Root Cause Analysis) until retry limit
```

## Tech stack

| Layer            | Choice                                                        |
|------------------|--------------------------------------------------------------|
| Backend          | Python 3.12, FastAPI, Pydantic v2, AsyncIO                    |
| Agent framework  | LangGraph, minimal LangChain, custom loops where it pays off  |
| LLM providers    | OpenRouter, Gemini, OpenAI, Anthropic (pluggable router)      |
| Default model    | Gemini free tier                                             |
| Frontend         | Next.js (App Router), TypeScript, Tailwind CSS               |
| Database         | SQLite now, repository abstraction for PostgreSQL            |
| Queue            | In-memory now, Redis-ready interface                         |
| Sandboxing       | Docker + Docker Compose, CPU/memory/timeout limits          |

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Database schema](docs/SCHEMA.md)
- [Deployment plan](docs/DEPLOYMENT.md)
- [Roadmap](docs/ROADMAP.md)

## Build phases

This project is delivered in confirmable phases:

| Phase | Scope                              | Status        |
|-------|------------------------------------|---------------|
| 1     | Architecture + folder structure    | ✅ complete    |
| 2     | Backend implementation             | ✅ complete    |
| 3     | Sandbox implementation             | ✅ complete    |
| 4     | Agent workflow (LangGraph)         | ✅ complete    |
| 5     | Frontend                           | ✅ complete    |
| 6     | Docker + deployment                | ✅ complete    |

## Quickstart

### Option A — Docker Compose (recommended)

Requires Docker. The API launches disposable sandbox containers via the host
Docker socket, so the sandbox images must be built once first.

```bash
# 1. Configure (optional but recommended for real fixes)
cp .env.example .env          # add a free GEMINI_API_KEY for live patching

# 2. Build the disposable sandbox execution images (one time)
make sandbox-images           # or: docker compose --profile images build

# 3. Start the stack (API on :8000, dashboard on :3000)
make up                       # or: docker compose up --build

# 4. Open the dashboard
open http://localhost:3000
```

Without an LLM key the agent still runs end-to-end using an offline stub (it
will clone, detect, and test, but won't produce meaningful fixes). Add a free
[Gemini API key](https://aistudio.google.com/app/apikey) to `.env` to enable
real patch generation.

Stop the stack with `make down`. Tail logs with `make logs`.

### Option B — Local processes (no app containers)

Run the backend and frontend directly. Docker is still required for the
agent to execute repos in sandboxes (`make sandbox-images` once).

```bash
# Backend (FastAPI + worker) on :8000
make backend-install
make backend-dev

# Frontend (Next.js) on :3000, in a second terminal
make frontend-install
make frontend-dev
```

Run `make help` to see all available targets.

### Notes

- **Docker-out-of-Docker:** the `api` service mounts `/var/run/docker.sock` so
  it can create sibling sandbox containers. The API container never executes
  untrusted repository code itself.
- **Dashboard API URL:** `NEXT_PUBLIC_API_BASE_URL` is baked at build time
  (defaults to `http://localhost:8000`) because the browser calls the API
  directly. Override it via the root `.env` before `docker compose build` if the
  API is exposed elsewhere.
- **Data persistence:** the SQLite database lives in the `autofix-data` Docker
  volume (`/app/data` in the container).
