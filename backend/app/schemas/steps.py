"""Agent step DTOs (per LangGraph node, for observability + UI reasoning view)."""

from __future__ import annotations

from app.schemas.common import ORMModel
from app.schemas.enums import AgentStepStatus, AgentStepType


class AgentStepOut(ORMModel):
    id: str
    job_id: str
    execution_id: str | None
    seq: int
    type: AgentStepType
    role: str | None
    status: AgentStepStatus
    input_summary: str | None
    output_summary: str | None
    reasoning: str | None
    tokens_in: int
    tokens_out: int
    cost_usd: float
    duration_ms: int | None
    error: str | None
    created_at: str
