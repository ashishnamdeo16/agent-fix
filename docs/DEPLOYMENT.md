# Production Deployment Plan

The MVP is local-first (Docker Compose on a laptop). This document describes
the path from there to a small production deployment, keeping operating cost
low and the architecture intact.

> Full Compose files and Dockerfiles land in **Phase 6**. This is the plan.

---

## 1. Topology

### Local (MVP)
```
docker compose:
  ├── frontend      Next.js (dev or static export)
  ├── api           FastAPI + in-process worker + in-memory queue
  ├── (volume) data SQLite db + workspaces + logs
  └── docker.sock   mounted so api can spawn sandbox containers
```

### Production (small)
```
  Load balancer (TLS)
        │
   ┌────┴─────┐
   │ frontend │  static/CDN or container
   └────┬─────┘
        │ /api
   ┌────▼─────┐     ┌──────────┐
   │   api    │────▶│  Redis   │  queue + pub/sub for SSE fan-out
   └────┬─────┘     └────┬─────┘
        │                │
   ┌────▼─────┐     ┌────▼─────────┐
   │ Postgres │     │ agent workers│ N replicas, each with its own
   └──────────┘     └────┬─────────┘ sandbox runner
                         │
                  ┌──────▼───────┐
                  │ sandbox host │ Docker / Firecracker pool, isolated
                  └──────────────┘
```

Key change from MVP: the in-process worker becomes **separate worker
containers** pulling from **Redis**, the DB becomes **PostgreSQL**, and SSE is
fanned out via Redis pub/sub so any API replica can serve any client.

---

## 2. Migration steps (no rewrites, only config/driver swaps)

1. **Database:** set `DATABASE_URL` to `postgresql+asyncpg://...`. Repository
   implementations already abstract SQL; run the Postgres migration set.
2. **Queue:** set `QUEUE_BACKEND=redis`, `REDIS_URL=...`. The `JobQueue`
   interface has a Redis backend; workers consume from it.
3. **Workers:** deploy the worker entrypoint as its own service/replica set
   (same image, different command). Scale horizontally.
4. **SSE fan-out:** API publishes job events to Redis; each API replica
   subscribes and relays to connected clients.
5. **Sandbox isolation:** move from shared Docker socket to a dedicated sandbox
   host or a microVM runtime (gVisor / Firecracker / Kata) for stronger
   isolation. Keep the `SandboxManager` interface; add a runtime backend.

---

## 3. Container images

| Image                     | Base                         | Purpose                       |
|---------------------------|------------------------------|-------------------------------|
| `autofix/api`             | `python:3.12-slim`           | FastAPI app + workers         |
| `autofix/frontend`        | `node:22-alpine`             | Next.js build/serve           |
| `autofix/sandbox-python`  | `python:3.12-slim`           | Python repo execution sandbox |
| `autofix/sandbox-node`    | `node:22-slim`               | Node repo execution sandbox   |

Sandbox images are prebuilt and pinned; the agent never builds images from
untrusted repo content.

---

## 4. Configuration & secrets

- All config via environment variables (see `.env.example`); 12-factor.
- Secrets (LLM keys, DB creds) from a secrets manager (Doppler / Vault / cloud
  KMS), never baked into images.
- Per-environment overrides through `APP_ENV`.

---

## 5. Security hardening (prod)

- Sandbox host runs with no inbound network; egress allowlist only.
- Containers: non-root, read-only rootfs, dropped caps, seccomp/AppArmor,
  `--pids-limit`, CPU/memory cgroup caps, `--network none` for test phase.
- API behind TLS; rate limiting; auth (API keys / OAuth) before multi-tenant.
- Job-level budgets (tokens, USD, wall-clock) enforced server-side.
- Orphan-container reaper as a sidecar/cron.

---

## 6. Observability in prod

- Ship JSON logs to a collector (Loki / CloudWatch / Datadog).
- Export OpenTelemetry traces from LangGraph spans.
- Metrics (queue depth, job duration, resolve rate, cost/job) to Prometheus +
  Grafana dashboard mirroring the in-app dashboard.
- Alerts on: queue backlog, sandbox failures, budget breaches, error rate.

---

## 7. Scaling & cost levers

- Start at 1 API + 1 worker; scale workers with queue depth.
- Cache cloned repos and dependency layers to cut setup time/cost.
- Route cheaper models for early roles (summarize/triage), stronger models only
  for patch generation; budgets keep cost bounded.
- Spot/preemptible instances for the sandbox pool (jobs are retryable).

---

## 8. CI/CD

- PR pipeline: lint (ruff), type-check (mypy), unit + integration tests, build
  images, run a tiny end-to-end smoke (fix a known-broken fixture repo).
- Tag-based deploys; migrations run as a pre-deploy job; blue/green for API.
