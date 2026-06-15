"""Background worker pool that drains the queue and runs jobs.

Owns the job lifecycle (status transitions, started/finished timestamps,
terminal events) and delegates the actual work to the injected ``JobRunner``.
Concurrency is bounded by ``worker_concurrency``; each job is wrapped in a
wall-clock deadline so a stuck job cannot run forever.
"""

from __future__ import annotations

import asyncio

from app.core.config import Settings
from app.core.logging import bind_contextvars, clear_contextvars, get_logger
from app.core.security import RepoCoordinates
from app.db.repositories.uow import UnitOfWorkFactory
from app.observability.events import EventBroker
from app.queue.base import JobQueue
from app.schemas.enums import JobStatus
from app.services.repository_manager import RepositoryManager
from app.services.runner import JobRunContext, JobRunner, JobRunResult

log = get_logger(__name__)


class Worker:
    def __init__(
        self,
        *,
        settings: Settings,
        queue: JobQueue,
        uow_factory: UnitOfWorkFactory,
        broker: EventBroker,
        runner: JobRunner,
        repository_manager: RepositoryManager,
    ) -> None:
        self._settings = settings
        self._queue = queue
        self._uow_factory = uow_factory
        self._broker = broker
        self._runner = runner
        self._repos = repository_manager
        self._tasks: list[asyncio.Task[None]] = []
        self._stopping = asyncio.Event()

    def start(self) -> None:
        for i in range(max(1, self._settings.worker_concurrency)):
            self._tasks.append(asyncio.create_task(self._loop(i), name=f"worker-{i}"))
        log.info("worker.started", concurrency=len(self._tasks))

    async def stop(self) -> None:
        self._stopping.set()
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        log.info("worker.stopped")

    async def _loop(self, worker_index: int) -> None:
        while not self._stopping.is_set():
            try:
                task = await self._queue.dequeue()
            except asyncio.CancelledError:
                break
            try:
                await self._process(task.job_id)
            except asyncio.CancelledError:
                break
            except Exception as exc:  # noqa: BLE001 - last-resort guard
                log.error("worker.unhandled", worker=worker_index, error=str(exc))
            finally:
                await self._queue.task_done()

    async def _process(self, job_id: str) -> None:
        bind_contextvars(job_id=job_id)
        try:
            ctx = await self._begin(job_id)
            if ctx is None:
                return
            try:
                result = await asyncio.wait_for(
                    self._runner.run(ctx),
                    timeout=self._settings.job_deadline_seconds,
                )
            except TimeoutError:
                result = JobRunResult(
                    status=JobStatus.FAILED,
                    error=f"Job exceeded deadline of {self._settings.job_deadline_seconds}s.",
                )
            except Exception as exc:  # noqa: BLE001
                result = JobRunResult(status=JobStatus.FAILED, error=str(exc))
            await self._finish(job_id, result)
        finally:
            clear_contextvars()

    async def _begin(self, job_id: str) -> JobRunContext | None:
        async with self._uow_factory() as uow:
            job = await uow.jobs.get(job_id)
            if job is None:
                log.warning("worker.job_missing", job_id=job_id)
                return None
            repository = await uow.repositories.get(job.repository_id)
            if repository is None:
                await uow.jobs.set_status(job, JobStatus.FAILED)
                job.error = "Repository record not found."
                return None

            from app.core.utils import now_iso

            await uow.jobs.set_status(job, JobStatus.RUNNING)
            job.started_at = now_iso()
            repo_url = repository.url
            repository_id = repository.id

        coords = self._coords_from_url(repo_url)
        await self._broker.publish_status(job_id, JobStatus.RUNNING)
        return JobRunContext(
            job_id=job_id,
            repository_id=repository_id,
            coordinates=coords,
            settings=self._settings,
            uow_factory=self._uow_factory,
            broker=self._broker,
        )

    async def _finish(self, job_id: str, result: JobRunResult) -> None:
        from app.core.utils import now_iso

        async with self._uow_factory() as uow:
            job = await uow.jobs.get(job_id)
            if job is None:
                return
            await uow.jobs.set_status(job, result.status)
            job.finished_at = now_iso()
            job.error = result.error
            job.report_md = result.report_md
            job.diff = result.diff
            job.pr_summary = result.pr_summary

        await self._broker.publish_status(job_id, result.status, error=result.error)
        if result.report_md or result.diff or result.pr_summary:
            await self._broker.publish_report(
                job_id,
                report_md=result.report_md,
                diff=result.diff,
                pr_summary=result.pr_summary,
            )
        await self._broker.mark_terminated(job_id)
        log.info("worker.job_finished", job_id=job_id, status=result.status.value)

    def _coords_from_url(self, repo_url: str) -> RepoCoordinates:
        # Repo URL was validated at creation; re-parse to rebuild coordinates.
        return self._repos.validate(repo_url)
