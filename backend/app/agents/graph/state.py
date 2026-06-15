"""The shared state threaded through the LangGraph workflow.

A single Pydantic model carries everything the nodes read and write. Nodes are
(conceptually) pure functions ``AgentState -> partial update``; all side effects
(Docker, LLM, DB) happen through injected dependencies, never on the state.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.agents.schemas import (
    CriticVerdict,
    FixPlan,
    PatchCandidate,
    RetryDecision,
    RootCause,
    StructuredFailure,
)
from app.sandbox.models import EnvDetection, TestSummary
from app.schemas.enums import Language


class IterationRecord(BaseModel):
    iteration: int
    result: str
    passed: int
    failed: int
    strategy: str | None = None


class AgentState(BaseModel):
    # ---- identity ----
    job_id: str
    repository_id: str
    repo_url: str
    commit: str | None = None
    language: Language = Language.UNKNOWN

    # ---- limits ----
    max_retries: int = 5
    retry_count: int = 0

    # ---- repo / environment ----
    present_files: list[str] = Field(default_factory=list)
    repo_summary: str = ""
    env: EnvDetection | None = None
    install_ok: bool = False
    install_log: str = ""

    # ---- testing ----
    baseline: TestSummary | None = None
    last_test: TestSummary | None = None

    # ---- reasoning artifacts ----
    failures: list[StructuredFailure] = Field(default_factory=list)
    root_cause: RootCause | None = None
    plan: FixPlan | None = None
    patch: PatchCandidate | None = None
    critic: CriticVerdict | None = None
    retry_decision: RetryDecision | None = None
    retry_guidance: str | None = None

    # ---- history ----
    iterations: list[IterationRecord] = Field(default_factory=list)

    # ---- outcome ----
    resolved: bool = False
    aborted: bool = False
    abort_reason: str | None = None
    final_diff: str = ""
    report_md: str = ""
    pr_summary: str = ""

    # ---- accounting (mirrors BudgetTracker; for the report) ----
    tokens_used: int = 0
    cost_usd: float = 0.0

    model_config = {"arbitrary_types_allowed": True}
