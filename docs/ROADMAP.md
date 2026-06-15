# Roadmap — toward SWE-bench-level performance

The MVP proves the loop: clone → detect → fail → analyze → patch → retest →
report. This roadmap describes how it grows into a system that can resolve a
meaningful fraction of SWE-bench-style tasks while staying affordable.

---

## Stage 0 — MVP (this build)
- Single-model agent, Python + Node repos, Docker sandbox, SQLite, in-memory
  queue, live dashboard, bounded retries and budgets.
- Goal: reliably fix simple, localized test failures end to end.

## Stage 1 — Better context & localization
- **Repository map**: build a symbol/import graph; feed the agent only relevant
  files (retrieval over the repo) instead of whole files.
- **Failure-to-file localization**: rank suspect files from tracebacks + test
  ids + code search (BM25 + embeddings).
- **Embeddings index** per repo (cached) for semantic retrieval.
- Metric target: improve correct-file localization rate.

## Stage 2 — Stronger patching
- **Structured edits**: prefer minimal, syntactically-validated diffs (AST-aware
  edits, hunk-level application with conflict detection).
- **Self-repair loop**: compile/lint/typecheck patches before running tests;
  feed errors back to the Patch agent.
- **Multiple candidates**: generate N patches, run them in parallel sandboxes,
  keep the best by Evaluation verdict (best-of-N).

## Stage 3 — True multi-agent
- Separate models per role; Planner decomposes into sub-tasks; Debug runs
  hypothesis-driven instrumentation (add prints/logging, re-run, observe).
- **Critic** gates every patch with a rubric; **Retry Planner** chooses among
  strategies (broaden context, change approach, revert, split).
- Concurrency: independent sub-tasks fixed in parallel and merged.

## Stage 4 — Evaluation harness & benchmarking
- Adopt the **SWE-bench** task format (problem statement + repo@commit + gold
  tests). Run the agent over a held-out subset; report resolve rate, cost/task,
  retries/task, regression rate.
- Per-change regression suite to prevent quality drops; leaderboard in the app.

## Stage 5 — Learning from experience
- Persist successful trajectories; retrieve similar past fixes as few-shot
  exemplars (trajectory memory).
- Fine-tune / distill smaller models on accepted patches to cut cost.
- Auto-tune prompts and role routing from outcome metrics.

## Stage 6 — Scale & isolation
- microVM sandboxes (Firecracker/gVisor) for strong isolation at scale.
- Worker pool on spot instances; repo/dep layer caching; warm sandbox pools.
- Multi-tenant auth, quotas, and per-tenant budgets.

---

## North-star metrics
- **Resolve rate** (tests green without introducing regressions).
- **Cost per resolved task** (USD).
- **Mean retries to resolution**.
- **Localization accuracy** (correct files identified).
- **Regression rate** (previously passing tests broken).

Each stage is independently shippable and measured against these metrics, so
progress toward SWE-bench-level performance is continuous and observable.
