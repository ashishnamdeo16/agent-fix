# AutoFix Agent — Context Pack

> **Start here.** This folder is a self-contained handoff package so any developer
> or AI agent can resume work on AutoFix Agent without prior context. Read the
> files in order; each is short and purpose-built.

## What is AutoFix Agent?

An autonomous software-engineering agent. Give it a GitHub repo URL; it clones
the repo, finds failing tests, reasons about the failures with an LLM, generates
and validates patches inside disposable Docker sandboxes, and iterates until the
test suite passes (or a retry limit is hit). It then emits a reasoning report, a
Git diff, and a PR summary. Think SWE-bench / Devin / OpenHands / Cursor Agent,
but local-first and free to operate.

## Read these in order

| #  | File                                             | What you'll learn                                            |
|----|--------------------------------------------------|-------------------------------------------------------------|
| 1  | [`PROJECT-OVERVIEW.md`](PROJECT-OVERVIEW.md)     | Goals, requirements, tech stack, design principles          |
| 2  | [`CURRENT-STATE.md`](CURRENT-STATE.md)           | What's built, what works, known limitations, git state      |
| 3  | [`CODEBASE-MAP.md`](CODEBASE-MAP.md)             | File-by-file tour of backend + frontend                     |
| 4  | [`DEV-GUIDE.md`](DEV-GUIDE.md)                    | How to install, run, test, lint, build (local + Docker)     |
| 5  | [`AGENT-WORKFLOW.md`](AGENT-WORKFLOW.md)         | The LangGraph state machine, roles, prompts, LLM routing    |
| 6  | [`API-REFERENCE.md`](API-REFERENCE.md)           | Every HTTP + SSE endpoint                                    |
| 7  | [`CONVENTIONS.md`](CONVENTIONS.md)               | Coding patterns to follow when extending the code           |
| 8  | [`NEXT-STEPS.md`](NEXT-STEPS.md)                 | Backlog, gotchas, and concrete next tasks                   |

## Deeper design docs (already in the repo)

The `docs/` folder at the repo root holds the original design documents:

- `docs/ARCHITECTURE.md` — full service breakdown and data flow
- `docs/SCHEMA.md` — database schema + ER model
- `docs/DEPLOYMENT.md` — local → production deployment plan
- `docs/ROADMAP.md` — path toward SWE-bench-level performance

This context pack summarizes and cross-references those; use `docs/` for depth.

## 60-second orientation

- **Backend:** Python 3.12, FastAPI, SQLAlchemy (async SQLite), LangGraph agent,
  Docker sandboxes. Lives in `backend/`.
- **Frontend:** Next.js 16 + TypeScript + Tailwind dashboard. Lives in `frontend/`.
- **Sandboxes:** disposable Docker containers built from `sandbox-images/`.
- **Run it:** `make sandbox-images && make up`, then open `http://localhost:3000`.
- **Status:** All 6 build phases complete. MVP is end-to-end functional.
