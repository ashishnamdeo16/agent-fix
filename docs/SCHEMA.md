# Database Schema

SQLite for the MVP, accessed through a **repository abstraction** so the same
domain code runs on PostgreSQL later. IDs are UUID strings (text) for portable,
collision-free identifiers across backends. Timestamps are UTC ISO-8601.

> Engine note: under SQLite we enable `PRAGMA foreign_keys = ON` and WAL mode.
> Under PostgreSQL the same DDL maps to native `uuid`, `jsonb`, and `timestamptz`.

---

## Entity-relationship overview

```
Repositories 1───* Jobs 1───* Executions 1───* AgentSteps
                    │              │
                    │              └───* Patches
                    │              └───* Metrics
                    └──────────────────* Metrics (job-level rollups)
```

- A **Repository** can have many **Jobs** (re-runs over time).
- A **Job** is one end-to-end attempt and owns many **Executions** (one per
  retry iteration, plus the baseline).
- An **Execution** records test runs and owns **AgentSteps**, **Patches**, and
  **Metrics**.

---

## Enums

```
JobStatus       = PENDING | QUEUED | RUNNING | SUCCEEDED | FAILED | EXHAUSTED | CANCELLED
ExecutionPhase  = BASELINE | RETRY
ExecutionResult = PASS | FAIL | ERROR | TIMEOUT
AgentStepType   = INTAKE | ANALYSIS | ENV_DETECT | DEPS_INSTALL | BASELINE_TEST |
                  FAILURE_EXTRACT | ROOT_CAUSE | FIX_PLAN | PATCH_GEN |
                  PATCH_VALIDATE | RETEST | RETRY_PLAN | REPORT
AgentStepStatus = STARTED | SUCCEEDED | FAILED | SKIPPED
PatchStatus     = PROPOSED | REJECTED_BY_CRITIC | APPLIED | REVERTED | FAILED
Language        = PYTHON | NODE | UNKNOWN
```

---

## Tables

### `repositories`
One row per source repository.

| Column         | Type      | Notes                                        |
|----------------|-----------|----------------------------------------------|
| id             | TEXT PK   | UUID                                         |
| url            | TEXT      | normalized clone URL, unique                 |
| host           | TEXT      | e.g. `github.com`                            |
| owner          | TEXT      | org/user                                     |
| name           | TEXT      | repo name                                    |
| default_branch | TEXT      | resolved at clone time                       |
| language       | TEXT      | `Language` enum                              |
| size_mb        | REAL      | measured after clone                         |
| created_at     | TEXT      | UTC ISO-8601                                 |
| updated_at     | TEXT      |                                              |

Indexes: `UNIQUE(url)`.

### `jobs`
One end-to-end autofix attempt.

| Column          | Type    | Notes                                            |
|-----------------|---------|--------------------------------------------------|
| id              | TEXT PK | UUID                                             |
| repository_id   | TEXT FK | → repositories.id                                |
| status          | TEXT    | `JobStatus`                                      |
| commit_sha      | TEXT    | resolved HEAD at clone                           |
| max_retries     | INTEGER | snapshot of config at creation                   |
| retry_count     | INTEGER | iterations consumed                              |
| model_provider  | TEXT    | provider used (router default)                   |
| model_name      | TEXT    | model used                                       |
| token_budget    | INTEGER | from `MAX_TOKENS_PER_JOB`                         |
| cost_budget_usd | REAL    | from `MAX_USD_PER_JOB`                            |
| tokens_used     | INTEGER | running total                                    |
| cost_usd        | REAL    | running total                                    |
| error           | TEXT    | failure reason if aborted                        |
| report_md       | TEXT    | final reasoning report (markdown)                |
| diff            | TEXT    | final unified Git diff                           |
| pr_summary      | TEXT    | generated PR title/body                          |
| created_at      | TEXT    |                                                  |
| started_at      | TEXT    | nullable                                         |
| finished_at     | TEXT    | nullable                                         |

Indexes: `(repository_id)`, `(status)`, `(created_at)`.

### `executions`
One iteration of the loop (baseline run, then one per retry).

| Column        | Type    | Notes                                        |
|---------------|---------|----------------------------------------------|
| id            | TEXT PK | UUID                                         |
| job_id        | TEXT FK | → jobs.id                                    |
| iteration     | INTEGER | 0 = baseline, 1..n = retries                 |
| phase         | TEXT    | `ExecutionPhase`                             |
| result        | TEXT    | `ExecutionResult`                            |
| sandbox_id    | TEXT    | container id/name (audit)                    |
| tests_total   | INTEGER |                                              |
| tests_passed  | INTEGER |                                              |
| tests_failed  | INTEGER |                                              |
| tests_skipped | INTEGER |                                              |
| duration_ms   | INTEGER | wall-clock for the test run                  |
| logs_path     | TEXT    | pointer to stored raw logs                   |
| created_at    | TEXT    |                                              |

Indexes: `(job_id)`, `UNIQUE(job_id, iteration)`.

### `agent_steps`
Per-node record of the LangGraph workflow (observability + replay).

| Column         | Type    | Notes                                        |
|----------------|---------|----------------------------------------------|
| id             | TEXT PK | UUID                                         |
| job_id         | TEXT FK | → jobs.id                                    |
| execution_id   | TEXT FK | → executions.id (nullable for global steps)  |
| seq            | INTEGER | monotonically increasing per job             |
| type           | TEXT    | `AgentStepType`                              |
| role           | TEXT    | planner/debug/patch/critic/retry (nullable)  |
| status         | TEXT    | `AgentStepStatus`                            |
| input_summary  | TEXT    | truncated/structured                         |
| output_summary | TEXT    | truncated/structured                         |
| reasoning      | TEXT    | model reasoning surfaced to UI               |
| tokens_in      | INTEGER |                                              |
| tokens_out     | INTEGER |                                              |
| cost_usd       | REAL    |                                              |
| duration_ms    | INTEGER |                                              |
| error          | TEXT    | nullable                                     |
| created_at     | TEXT    |                                              |

Indexes: `(job_id, seq)`, `(execution_id)`, `(type)`.

### `patches`
Candidate and applied code changes.

| Column         | Type    | Notes                                        |
|----------------|---------|----------------------------------------------|
| id             | TEXT PK | UUID                                         |
| job_id         | TEXT FK | → jobs.id                                    |
| execution_id   | TEXT FK | → executions.id                              |
| iteration      | INTEGER | which retry produced it                      |
| status         | TEXT    | `PatchStatus`                                |
| diff           | TEXT    | unified diff                                 |
| files_changed  | INTEGER |                                              |
| additions      | INTEGER |                                              |
| deletions      | INTEGER |                                              |
| rationale      | TEXT    | why this patch (from Patch agent)            |
| critic_verdict | TEXT    | approve/reject + reasons (from Critic)       |
| critic_score   | REAL    | 0..1 confidence                              |
| created_at     | TEXT    |                                              |

Indexes: `(job_id)`, `(execution_id)`, `(status)`.

### `metrics`
Flexible time-series / rollup metrics (key-value with scope).

| Column       | Type    | Notes                                                |
|--------------|---------|------------------------------------------------------|
| id           | TEXT PK | UUID                                                 |
| job_id       | TEXT FK | → jobs.id                                            |
| execution_id | TEXT FK | nullable                                             |
| scope        | TEXT    | `job` | `execution` | `step`                        |
| name         | TEXT    | e.g. `tokens_total`, `cost_usd`, `resolve_delta`     |
| value_num    | REAL    | numeric value                                        |
| value_json   | TEXT    | structured payload (JSON) when not a scalar          |
| created_at   | TEXT    |                                                      |

Indexes: `(job_id, name)`, `(scope)`.

---

## DDL sketch (SQLite dialect)

> Authoritative migrations live in `backend/app/db/migrations/` (Phase 2).
> This sketch documents intent.

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE repositories (
  id TEXT PRIMARY KEY,
  url TEXT NOT NULL UNIQUE,
  host TEXT NOT NULL,
  owner TEXT,
  name TEXT,
  default_branch TEXT,
  language TEXT NOT NULL DEFAULT 'UNKNOWN',
  size_mb REAL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE jobs (
  id TEXT PRIMARY KEY,
  repository_id TEXT NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
  status TEXT NOT NULL DEFAULT 'PENDING',
  commit_sha TEXT,
  max_retries INTEGER NOT NULL,
  retry_count INTEGER NOT NULL DEFAULT 0,
  model_provider TEXT, model_name TEXT,
  token_budget INTEGER, cost_budget_usd REAL,
  tokens_used INTEGER NOT NULL DEFAULT 0,
  cost_usd REAL NOT NULL DEFAULT 0,
  error TEXT, report_md TEXT, diff TEXT, pr_summary TEXT,
  created_at TEXT NOT NULL, started_at TEXT, finished_at TEXT
);
CREATE INDEX idx_jobs_repo ON jobs(repository_id);
CREATE INDEX idx_jobs_status ON jobs(status);

CREATE TABLE executions (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  iteration INTEGER NOT NULL,
  phase TEXT NOT NULL,
  result TEXT,
  sandbox_id TEXT,
  tests_total INTEGER, tests_passed INTEGER,
  tests_failed INTEGER, tests_skipped INTEGER,
  duration_ms INTEGER, logs_path TEXT,
  created_at TEXT NOT NULL,
  UNIQUE(job_id, iteration)
);

CREATE TABLE agent_steps (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  execution_id TEXT REFERENCES executions(id) ON DELETE CASCADE,
  seq INTEGER NOT NULL,
  type TEXT NOT NULL, role TEXT, status TEXT NOT NULL,
  input_summary TEXT, output_summary TEXT, reasoning TEXT,
  tokens_in INTEGER DEFAULT 0, tokens_out INTEGER DEFAULT 0,
  cost_usd REAL DEFAULT 0, duration_ms INTEGER, error TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX idx_steps_job_seq ON agent_steps(job_id, seq);

CREATE TABLE patches (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  execution_id TEXT REFERENCES executions(id) ON DELETE CASCADE,
  iteration INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'PROPOSED',
  diff TEXT NOT NULL,
  files_changed INTEGER, additions INTEGER, deletions INTEGER,
  rationale TEXT, critic_verdict TEXT, critic_score REAL,
  created_at TEXT NOT NULL
);
CREATE INDEX idx_patches_job ON patches(job_id);

CREATE TABLE metrics (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  execution_id TEXT REFERENCES executions(id) ON DELETE CASCADE,
  scope TEXT NOT NULL, name TEXT NOT NULL,
  value_num REAL, value_json TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX idx_metrics_job_name ON metrics(job_id, name);
```
