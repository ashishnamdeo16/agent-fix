"""Execution endpoints (read-side): per-job test iterations."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_container
from app.container import Container
from app.schemas.executions import ExecutionOut

router = APIRouter(prefix="/jobs/{job_id}/executions", tags=["executions"])


@router.get("", response_model=list[ExecutionOut])
async def list_executions(
    job_id: str,
    container: Container = Depends(get_container),
) -> list[ExecutionOut]:
    async with container.uow_factory() as uow:
        executions = await uow.executions.list_for_job(job_id)
        return [ExecutionOut.model_validate(e) for e in executions]
