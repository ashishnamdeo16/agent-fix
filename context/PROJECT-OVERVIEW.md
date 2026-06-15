# 1 · Project Overview

## The product

AutoFix Agent is an autonomous software-engineering agent. End-to-end flow:

1. Accept a GitHub repository URL.
2. Clone the repo into an isolated workspace.
3. Detect the project type (Python / Node.js) and its install + test commands.
4. Run the test suite to establish a baseline (find the failing tests).
5. Analyze failures into structured root-cause hypotheses (LLM).
6. Plan a fix, then generate a candidate patch (LLM).
7. Critique/validate the patch before applying (LLM critic).
8. Apply the patch inside a disposable Docker sandbox.
9. Re-run the tests.
10. Iterate (root cause → plan → patch → critic → retest) until green or the
    retry limit is reached.
11. Produce a reasoning report (Markdown), a Git diff, and a PR summary.

## Non-negotiable design principles

- **Clean architecture / modular monolith.** Four logical services (API, Agent,
  Sandbox, Evaluation) inside one FastAPI process, with boundaries drawn so each
  can later be extracted into its own deployable unit.
- **Dependency inversion.** Everything behind an interface: `JobQueue`,
  `SandboxManager`, `LLMClient`, repository pattern + `UnitOfWork`. Swap SQLite→
  Postgres, in-memory queue→Redis, Docker→microVM without touching call sites.
- **Local-first & free to operate.** Runs with zero API keys (offline LLM stub)
  and without a Docker daemon (graceful degradation). Default real model is the
  Gemini free tier.
- **First-class guardrails.** Per-job token budget, USD budget, retry cap, step
  timeouts, job deadline. Sandbox resource limits (CPU/memory/PIDs), no network,
  non-root, capability dropping.
- **Observability built in.** Structured logs, execution traces, per-step agent
  tracking, token/cost metrics, retry history, live SSE stream to the UI.
- **Security.** Repo URL allowlist + validation, isolated execution, never run
  untrusted code in the API process.

## Tech stack

| Layer            | Choice                                                       |
|------------------|-------------------------------------------------------------|
| Backend          | Python 3.12, FastAPI, Pydantic v2, AsyncIO                  |
| Agent framework  | LangGraph (state machine), minimal LangChain               |
| LLM providers    | Gemini (default), OpenAI, Anthropic, OpenRouter (pluggable) |
| Frontend         | Next.js 16 (App Router), TypeScript, Tailwind CSS v4        |
| Database         | SQLite (async via aiosqlite); repository abstraction for PG |
| Queue            | In-memory asyncio queue; `JobQueue` interface is Redis-ready|
| Sandboxing       | Docker + Docker Compose; CPU/memory/timeout limits          |
| Observability    | structlog (JSON), SSE event broker, span tracing            |

## Repository support (current)

- **Python:** detected via `pyproject.toml`, `requirements.txt`, `poetry.lock`,
  `setup.py`. Test runner: pytest (with `pytest-json-report`).
- **Node.js:** detected via `package.json` + lockfiles (npm/yarn/pnpm). Test
  runner: Jest output parser.

## Original brief (summary)

The user asked for a "production-grade MVP" delivered in six confirmable phases:
1. Architecture + folder structure → 2. Backend → 3. Sandbox → 4. Agent
workflow (LangGraph) → 5. Frontend → 6. Docker + deployment. All six are done
(see `CURRENT-STATE.md`).
