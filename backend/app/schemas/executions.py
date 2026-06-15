"""Execution DTOs (one per loop iteration: baseline + retries)."""

from __future__ import annotations

from app.schemas.common import ORMModel
from app.schemas.enums import ExecutionPhase, ExecutionResult


class ExecutionOut(ORMModel):
    id: str
    job_id: str
    iteration: int
    phase: ExecutionPhase
    result: ExecutionResult | None
    sandbox_id: str | None
    tests_total: int | None
    tests_passed: int | None
    tests_failed: int | None
    tests_skipped: int | None
    duration_ms: int | None
    created_at: str
