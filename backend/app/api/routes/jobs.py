"""Job endpoints: create, list, detail, and the live SSE event stream."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sse_starlette.sse import EventSourceResponse

from app.api.deps import get_broker, get_orchestrator
from app.core.errors import NotFoundError
from app.observability.events import EventBroker
from app.schemas.jobs import JobCreate, JobCreatedOut, JobDetail
from app.services.job_orchestrator import JobOrchestrator

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("", response_model=JobCreatedOut, status_code=202)
async def create_job(
    payload: JobCreate,
    orchestrator: JobOrchestrator = Depends(get_orchestrator),
) -> JobCreatedOut:
    job = await orchestrator.create_job(
        repo_url=payload.repo_url, max_retries=payload.max_retries
    )
    return JobCreatedOut.model_validate(job)


@router.get("", response_model=dict)
async def list_jobs(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    orchestrator: JobOrchestrator = Depends(get_orchestrator),
) -> dict:
    items, total = await orchestrator.list_jobs(limit=limit, offset=offset)
    return {
        "items": [i.model_dump() for i in items],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/{job_id}", response_model=JobDetail)
async def get_job(
    job_id: str,
    orchestrator: JobOrchestrator = Depends(get_orchestrator),
) -> JobDetail:
    detail = await orchestrator.get_job_detail(job_id)
    if detail is None:
        raise NotFoundError("Job not found.", details={"job_id": job_id})
    return detail


@router.get("/{job_id}/events")
async def stream_job_events(
    job_id: str,
    request: Request,
    orchestrator: JobOrchestrator = Depends(get_orchestrator),
    broker: EventBroker = Depends(get_broker),
) -> EventSourceResponse:
    job = await orchestrator.get_job(job_id)
    if job is None:
        raise NotFoundError("Job not found.", details={"job_id": job_id})

    async def event_generator():
        async for event in broker.subscribe(job_id):
            if await request.is_disconnected():
                break
            yield event.to_sse()

    return EventSourceResponse(event_generator())
