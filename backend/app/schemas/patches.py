"""Patch DTOs (candidate and applied diffs)."""

from __future__ import annotations

from app.schemas.common import ORMModel
from app.schemas.enums import PatchStatus


class PatchOut(ORMModel):
    id: str
    job_id: str
    execution_id: str | None
    iteration: int
    status: PatchStatus
    diff: str
    files_changed: int | None
    additions: int | None
    deletions: int | None
    rationale: str | None
    critic_verdict: str | None
    critic_score: float | None
    created_at: str
