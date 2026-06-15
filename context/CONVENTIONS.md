# 7 · Conventions

Follow these patterns so the codebase stays coherent.

## Backend (Python)

- **Python 3.12**, `from __future__ import annotations` at the top of modules.
- **Async everywhere** in the request/IO path. Blocking calls (e.g. the Docker
  SDK) are pushed to threads via `asyncio.to_thread`.
- **Pydantic v2** for all DTOs and structured LLM I/O. Use `model_validate` /
  `model_dump`. Settings via `pydantic-settings` (`core/config.py`).
- **Dependency inversion.** Program against interfaces, not implementations:
  - persistence → `UnitOfWork` + repository classes (never touch the session
    directly from services/nodes)
  - queue → `JobQueue`
  - sandbox → `SandboxManager`
  - LLM → `LLMClient`
  New backends should implement the existing interface and be selected in the
  relevant `factory.py`.
- **Composition root is `container.py`.** Wire new components there; expose them
  to routes via `api/deps.py`. Don't construct services ad hoc inside routes.
- **Errors:** raise subclasses of `AppError` (`core/errors.py`) for anything the
  API should surface; they map to HTTP codes automatically.
- **Logging:** use the structlog logger from `core/logging.py`. Job/request IDs
  are bound via contextvars — don't reinvent.
- **Observability:** when adding agent work, persist + emit through `JobReporter`
  so the UI sees it live. Wrap timed sections with `span`/`aspan`.
- **IDs / time:** use `new_id()`, `utc_now()`, `now_iso()` from `core/utils.py`.
- **Security:** never run untrusted repo code in the API process — only inside a
  `SandboxManager`. Validate any external URL via `core/security.py`.

### Linting / typing

- **ruff** is the linter (config in `pyproject.toml`). Some rules are
  intentionally ignored project-wide (`B008` FastAPI Depends, `S104`, `S105`,
  `UP042`, `UP046`). For deliberate local exceptions use a scoped `# noqa: CODE`
  with reasoning (existing examples: `S108` tmpfs use, `S110`/`S112` best-effort
  cleanup in sandbox code).
- **mypy** runs over `app`. Keep types honest; prefer `Mapped[...]` on models.
- Keep lines within ruff's limit; wrap long signatures rather than `# noqa: E501`.

### Tests

- Pure logic → unit tests (`tests/unit/`). End-to-end flows → integration
  (`tests/integration/`).
- Keep the suite **offline**: use `FakeSandbox` and `ScriptedLLMClient`/stub so CI
  needs no Docker or API keys (see `test_agent_graph.py`).
- Pydantic models named `Test*` (e.g. `TestSummary`) are excluded from pytest
  collection via config — keep that in mind when naming.

## Frontend (TypeScript / Next.js)

- **App Router** under `src/app/`. Server/client components per Next 16 norms;
  interactive pieces use `useJobStream` (SSE) and are client components.
- **Types mirror the backend** in `src/lib/types.ts` — keep them in sync with
  `backend/app/schemas/` whenever DTOs change.
- **All API access** goes through `src/lib/api.ts`. Don't scatter `fetch` calls.
- **Styling:** Tailwind v4 utility classes; dark theme defined in `globals.css`.
  Reuse the existing components (`Card`, `StatusBadge`, etc.) before adding new.
- **Type check** with `npm run typecheck` (there is no `next lint` in Next 16).

## Docs & process

- Keep `README.md` (root) quickstart accurate and the phase table current.
- Update `docs/SCHEMA.md` when models change; `docs/ARCHITECTURE.md` for
  structural changes; **and this `context/` pack** so the next agent stays
  oriented.
- Commit in small, reviewable units with clear messages (the repo currently has
  no commits — see `NEXT-STEPS.md`).
