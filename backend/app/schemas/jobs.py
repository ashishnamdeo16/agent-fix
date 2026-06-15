"""Job DTOs: creation request, summary, and detailed views."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel
from app.schemas.enums import JobStatus
from app.schemas.executions import ExecutionOut
from app.schemas.patches import PatchOut
from app.schemas.repositories import RepositoryOut
from app.schemas.steps import AgentStepOut


class JobCreate(BaseModel):
    repo_url: str = Field(..., examples=["https://github.com/owner/repo"])
    max_retries: int | None = Field(
        default=None, ge=0, le=20, description="Override the configured retry limit."
    )


class JobOut(ORMModel):
    id: str
    repository_id: str
    status: JobStatus
    commit_sha: str | None
    max_retries: int
    retry_count: int
    model_provider: str | None
    model_name: str | None
    token_budget: int | None
    cost_budget_usd: float | None
    tokens_used: int
    cost_usd: float
    error: str | None
    created_at: str
    started_at: str | None
    finished_at: str | None


class JobDetail(JobOut):
    """Full job view used by the dashboard detail page."""

    report_md: str | None = None
    diff: str | None = None
    pr_summary: str | None = None
    repository: RepositoryOut | None = None
    executions: list[ExecutionOut] = []
    steps: list[AgentStepOut] = []
    patches: list[PatchOut] = []


class JobCreatedOut(ORMModel):
    id: str
    status: JobStatus
