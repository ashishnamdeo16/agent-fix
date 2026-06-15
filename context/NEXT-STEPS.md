# 8 · Next Steps & Backlog

Concrete things the next session can pick up. Roughly ordered by value.

## Do this first

- [ ] **Make the initial git commit.** The repo is initialized but has zero
      commits; everything is untracked. Suggested:
      ```bash
      git add -A
      git commit -m "AutoFix Agent MVP: phases 1-6 (backend, sandbox, agent, frontend, docker)"
      ```
- [ ] **End-to-end smoke test with a real key.** Add `GEMINI_API_KEY` to `.env`,
      `make sandbox-images`, `make up`, submit a small failing Python repo, watch
      it go green in the dashboard.

## Reliability / scale

- [ ] **Wire the Redis queue.** The `JobQueue` interface and `[redis]` extra
      exist; implement a `RedisJobQueue` and select it via `queue/factory.py` when
      `QUEUE_BACKEND=redis`. Needed for multi-process/restart durability.
- [ ] **Postgres support.** Repository pattern + `[postgres]` extra are ready;
      validate `DATABASE_URL` with asyncpg and add Alembic migrations under
      `backend/app/db/migrations/`.
- [ ] **Harden the sandbox boundary for production.** API container runs as root
      for Docker socket access — switch to a socket proxy or rootless Docker (see
      `docs/DEPLOYMENT.md`).

## Agent quality (highest leverage on success rate)

- [ ] **Better patch generation:** feed more file context to the PatchWriter,
      support multi-file patches, and add a repair loop when `git apply` fails.
- [ ] **Smarter retry strategy:** use `RetryDecision` to vary temperature/model
      and avoid repeating failed approaches.
- [ ] **Localize failing tests** more precisely (map failures → source files) to
      tighten the context window and cost.
- [ ] **Evaluation harness:** flesh out `app/evaluation/` with pass-rate metrics
      over a fixed benchmark set (step toward SWE-bench-style eval — see
      `docs/ROADMAP.md`).

## Language / ecosystem coverage

- [ ] Expand beyond Python + Node: add detection + parsers for more runners
      (e.g. unittest, vitest, mocha, go test). Extend `sandbox/detect.py` and
      `sandbox/test_parsers.py` and add a sandbox image if needed.

## Frontend polish

- [ ] Surface budget usage (tokens/USD vs limits) live on the job page.
- [ ] Add cancel-job and retry-job actions.
- [ ] Diff syntax highlighting + per-file collapse in `DiffView`/`PatchList`.

## Ops

- [ ] CI pipeline: run `make backend-test`, `ruff`, `mypy`, and
      `npm run typecheck` on PRs (the test suite is already CI-safe/offline).
- [ ] Persist logs/metrics to a durable sink for production observability.

## Watch-outs (don't get surprised)

- Real jobs **require Docker** + pre-built sandbox images.
- `NEXT_PUBLIC_API_BASE_URL` is **baked at frontend build time**.
- Offline stub LLM produces non-functional patches — only for plumbing tests.
- In-memory queue loses jobs on restart.
- Keep `frontend/src/lib/types.ts` in sync with backend schemas.

## Where to look when...

- *Change job lifecycle* → `services/worker.py`, `services/job_orchestrator.py`
- *Change the agent loop* → `agents/graph/build.py`, `agents/graph/nodes.py`
- *Change prompts/roles* → `agents/prompts/templates.py`, `agents/roles.py`
- *Add config* → `core/config.py` + `.env.example`
- *Add an endpoint* → `api/routes/` + `api/deps.py` + a schema in `schemas/`
- *Change the sandbox* → `sandbox/docker_sandbox.py` (+ `sandbox/base.py` iface)
