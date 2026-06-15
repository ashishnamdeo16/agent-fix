# 4 · Developer Guide

All commands assume repo root: `/Users/ashishnamdeo/Downloads/agent-fix`.
Run `make help` to list every target.

## Prerequisites

- Python 3.12
- Node.js 20+ (22 recommended)
- Docker (required to run real jobs — the agent executes repos in sandboxes)
- An LLM API key for real fixes (free Gemini key recommended). Optional: the
  agent runs offline with a stub if no key is set.

## Option A — Docker Compose (recommended)

```bash
cp .env.example .env          # add GEMINI_API_KEY (optional but recommended)
make sandbox-images           # build sandbox exec images ONCE (required)
make up                       # api on :8000, dashboard on :3000
open http://localhost:3000
```

- `make up-d` runs detached; `make logs` tails; `make down` stops.
- The API mounts the host Docker socket to spawn sibling sandbox containers
  (Docker-out-of-Docker).
- `NEXT_PUBLIC_API_BASE_URL` is baked into the frontend at build time
  (default `http://localhost:8000`). Change it in `.env` before building if the
  API is exposed elsewhere.

## Option B — Local processes

```bash
# Terminal 1 — backend (FastAPI + worker) on :8000
make backend-install          # creates backend/.venv, installs -e ".[dev]"
make backend-dev              # uvicorn --reload

# Terminal 2 — frontend on :3000
make frontend-install
make frontend-dev
```

You still need Docker + `make sandbox-images` for the agent to run jobs.

Equivalent helper scripts exist: `scripts/dev_backend.sh`, `scripts/dev_frontend.sh`.

## Testing & quality

```bash
make backend-test             # pytest (cd backend && pytest -q)
make backend-lint             # ruff check app tests
cd backend && . .venv/bin/activate && mypy app    # type check
cd frontend && npm run typecheck                  # tsc --noEmit
make frontend-build           # production build sanity check
```

The backend test suite runs fully offline (fake sandbox + scripted/stub LLM), so
it works in CI without Docker or API keys.

## Configuration (`.env`)

All knobs are documented in `.env.example` and defined in
`backend/app/core/config.py` (`Settings`). Env var names are the upper-snake-case
of the field names (pydantic is case-insensitive). Key ones:

| Variable                | Default                         | Purpose                          |
|-------------------------|---------------------------------|----------------------------------|
| `APP_ENV`               | `local`                         | local/staging/production         |
| `LOG_FORMAT`            | `json`                          | `json` or `console`              |
| `DATABASE_URL`          | `sqlite+aiosqlite:///./data/...`| DB connection                    |
| `QUEUE_BACKEND`         | `memory`                        | `memory` (redis not wired yet)   |
| `WORKER_CONCURRENCY`    | `2`                             | concurrent jobs                  |
| `LLM_DEFAULT_PROVIDER`  | `gemini`                        | gemini/openai/anthropic/openrouter|
| `LLM_DEFAULT_MODEL`     | `gemini-2.0-flash`              | default model                    |
| `GEMINI_API_KEY`        | (unset → stub)                  | enables real fixes               |
| `MAX_RETRIES`           | `5`                             | agent retry cap                  |
| `MAX_TOKENS_PER_JOB`    | `200000`                        | token budget                     |
| `MAX_USD_PER_JOB`       | `0.50`                          | cost budget                      |
| `SANDBOX_CPU_LIMIT`     | `1.0`                           | per-sandbox CPUs                 |
| `SANDBOX_MEMORY_LIMIT`  | `2g`                            | per-sandbox memory               |
| `SANDBOX_NETWORK`       | `none`                          | sandbox network mode             |
| `REPO_ALLOWED_HOSTS`    | `github.com`                    | repo URL allowlist               |

Per-role model overrides: `LLM_PLANNER_MODEL`, `LLM_DEBUG_MODEL`,
`LLM_PATCH_MODEL`, `LLM_CRITIC_MODEL`.

## Common gotchas

- **"SandboxError / Docker unavailable":** start Docker, then
  `make sandbox-images`. Jobs fail fast (by design) when the daemon is down.
- **Sandbox image not found:** you skipped `make sandbox-images`.
- **Frontend can't reach API:** `NEXT_PUBLIC_API_BASE_URL` must point at where
  the browser (not the container) can reach the API. It's a build-time value.
- **Background uvicorn from a one-off shell dies:** start the server and hit it
  in the same shell invocation, or use `make up`.
- **Stub LLM "fixes" don't work:** that's expected without an API key.
