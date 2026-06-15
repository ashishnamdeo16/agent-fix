"""JobOrchestrator: creates jobs, enqueues work, and assembles detail views.

This is the application service the API layer talks to. It owns the job creation
transaction (validate URL -> upsert repo -> create job -> enqueue) and the
read-side aggregation used by the dashboard detail endpoint.
"""

from __future__ import annotations

from app.core.config import Settings
from app.core.logging import get_logger
from app.core.security import RepoCoordinates
from app.db.repositories.uow import UnitOfWorkFactory
from app.models.job import Job
from app.queue.base import JobQueue, JobTask
from app.schemas.enums import JobStatus
from app.schemas.executions import ExecutionOut
from app.schemas.jobs import JobDetail, JobOut
from app.schemas.patches import PatchOut
from app.schemas.repositories import RepositoryOut
from app.schemas.steps import AgentStepOut
from app.services.repository_manager import RepositoryManager

log = get_logger(__name__)


class JobOrchestrator:
    def __init__(
        self,
        *,
        settings: Settings,
        uow_factory: UnitOfWorkFactory,
        queue: JobQueue,
        repository_manager: RepositoryManager,
    ) -> None:
        self._settings = settings
        self._uow_factory = uow_factory
        self._queue = queue
        self._repos = repository_manager

    async def create_job(self, *, repo_url: str, max_retries: int | None) -> Job:
        coords: RepoCoordinates = self._repos.validate(repo_url)
        retries = max_retries if max_retries is not None else self._settings.max_retries

        async with self._uow_factory() as uow:
            repository_id = await self._repos.get_or_create(uow, coords)
            job = Job(
                repository_id=repository_id,
                status=JobStatus.QUEUED.value,
                max_retries=retries,
                model_provider=self._settings.llm_default_provider,
                model_name=self._settings.llm_default_model,
                token_budget=self._settings.max_tokens_per_job,
                cost_budget_usd=self._settings.max_usd_per_job,
            )
            await uow.jobs.add(job)
            job_id = job.id

        await self._queue.enqueue(JobTask(job_id=job_id))
        log.info("job.created", job_id=job_id, repo=coords.slug)

        # Re-read for a clean, fully-populated object.
        async with self._uow_factory() as uow:
            created = await uow.jobs.get(job_id)
            assert created is not None
            uow.session.expunge(created)
            return created

    async def get_job(self, job_id: str) -> Job | None:
        async with self._uow_factory() as uow:
            job = await uow.jobs.get(job_id)
            if job:
                uow.session.expunge(job)
            return job

    async def list_jobs(self, *, limit: int, offset: int) -> tuple[list[JobOut], int]:
        async with self._uow_factory() as uow:
            jobs = await uow.jobs.list(limit=limit, offset=offset)
            total = await uow.jobs.count()
            return [JobOut.model_validate(j) for j in jobs], total

    async def get_job_detail(self, job_id: str) -> JobDetail | None:
        async with self._uow_factory() as uow:
            job = await uow.jobs.get(job_id)
            if not job:
                return None
            repository = await uow.repositories.get(job.repository_id)
            executions = await uow.executions.list_for_job(job_id)
            steps = await uow.steps.list_for_job(job_id)
            patches = await uow.patches.list_for_job(job_id)

            detail = JobDetail.model_validate(job)
            detail.repository = (
                RepositoryOut.model_validate(repository) if repository else None
            )
            detail.executions = [ExecutionOut.model_validate(e) for e in executions]
            detail.steps = [AgentStepOut.model_validate(s) for s in steps]
            detail.patches = [PatchOut.model_validate(p) for p in patches]
            return detail
