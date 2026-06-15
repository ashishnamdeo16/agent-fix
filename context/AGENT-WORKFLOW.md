# 5 · Agent Workflow

The agent is a **LangGraph state machine**. Each node is an async method on
`GraphNodes` (`backend/app/agents/graph/nodes.py`) operating on a shared
`AgentState` (`backend/app/agents/graph/state.py`). The graph is assembled in
`backend/app/agents/graph/build.py`.

## High-level flow

```
Repository Intake → Repository Analysis → Environment Detection →
Dependency Installation → Baseline Test Run → Failure Extraction →
Root Cause Analysis → Fix Planning → Patch Generation →
Patch Validation (Critic) → Apply + Retest → Success?
   ├── Yes → Generate Report (diff + PR summary) → END
   └── No  → Retry Planner → (back to Root Cause Analysis) until MAX_RETRIES
Any unrecoverable error / budget exhaustion → set `aborted` → END
```

## Nodes (what each does)

1. **Intake / clone** — clone repo into the sandbox.
2. **Analysis** — inspect repo layout.
3. **Environment detection** — `detect.py`: language, package manager, install +
   test commands.
4. **Dependency installation** — run install inside the sandbox.
5. **Baseline test** — run tests, parse output (`test_parsers.py`) into a
   `TestSummary`. This identifies the failing tests.
6. **Failure extraction** — summarize failures into `StructuredFailure` (LLM:
   FailureSummarizer).
7. **Root cause** — `RootCause` hypotheses (LLM: Debugger).
8. **Plan** — `FixPlan` (LLM: Planner).
9. **Patch** — `PatchCandidate` unified diff (LLM: PatchWriter).
10. **Critic** — `CriticVerdict`: accept/reject the patch before applying
    (LLM: Critic).
11. **Apply + retest** — apply the diff in the sandbox, re-run tests.
12. **Retry planner** — `RetryDecision` whether/how to retry (LLM: RetryPlanner).
13. **Report** — `build_report()` (no LLM): Markdown reasoning report + git diff +
    PR summary.

Nodes catch exceptions and set `aborted` on the state so the workflow always
terminates cleanly. Every node reports progress via `JobReporter` (persist +
SSE event).

## Agent roles (`backend/app/agents/roles.py`)

`RoleSet` bundles six roles, each: builds a prompt from
`prompts/templates.py`, calls its `LLMClient`, and parses the JSON response into
a Pydantic model from `agents/schemas.py`.

| Role               | Output schema        | Job                                |
|--------------------|----------------------|------------------------------------|
| FailureSummarizer  | `StructuredFailure`  | Normalize raw test failures        |
| Debugger           | `RootCause`          | Hypothesize the cause              |
| Planner            | `FixPlan`            | Decide the fix approach            |
| PatchWriter        | `PatchCandidate`     | Produce a unified-diff patch       |
| Critic             | `CriticVerdict`      | Approve/reject before applying     |
| RetryPlanner       | `RetryDecision`      | Adjust strategy on failure         |

## LLM layer (`backend/app/agents/llm/`)

- **`LLMRouter`** picks a client per role: a real provider if its API key is set,
  otherwise the `StubLLMClient` (offline, schema-valid responses).
- **`BudgetedLLMClient`** wraps every call to enforce `MAX_TOKENS_PER_JOB` and
  `MAX_USD_PER_JOB` via a `BudgetTracker`; overruns abort the job.
- **`providers.py`** adapts LangChain chat models (Gemini/OpenAI/Anthropic/
  OpenRouter) to the `LLMClient` protocol and extracts token usage.
- **`pricing.py`** maps models → cost per 1K tokens for the USD budget.
- **`stub.py`**: `StubLLMClient` (offline) and `ScriptedLLMClient` (deterministic
  canned responses, used in `test_agent_graph.py`).
- JSON robustness: `extract_json` + `parse_into` tolerate fenced/markdown-wrapped
  LLM output.

## Runner (`backend/app/agents/runner.py`)

`LangGraphJobRunner` is what the worker actually calls:
1. Probe language via a lightweight temp clone (to pick python vs node sandbox
   image).
2. Create the sandbox.
3. Build LLM clients (`LLMRouter`) + `BudgetTracker`.
4. Compile and invoke the graph with `GraphDeps`.
5. Map the final `AgentState` → `JobRunResult` (status, patches, report, metrics).

## How to extend the agent

- **Add a role:** add a schema in `schemas.py`, a template in
  `prompts/templates.py`, a method in `roles.py`, wire it into the router and a
  node.
- **Add a node / change the loop:** edit `graph/nodes.py` + `graph/build.py`.
- **Add an LLM provider:** add an adapter in `llm/providers.py`, pricing in
  `pricing.py`, routing in `router.py`, a key field in `core/config.py`.
- **Test changes offline:** mirror `tests/integration/test_agent_graph.py` with a
  `FakeSandbox` + `ScriptedLLMClient` — no Docker or keys needed.
