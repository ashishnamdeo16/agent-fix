from __future__ import annotations

from sqlalchemy import select

from app.db.repositories.base import SQLAlchemyRepository
from app.models.job import Job
from app.schemas.enums import JobStatus


class JobRepo(SQLAlchemyRepository[Job]):
    model = Job

    async def list_by_status(self, status: JobStatus, *, limit: int = 50) -> list[Job]:
        stmt = (
            select(Job)
            .where(Job.status == status.value)
            .order_by(Job.created_at.desc())
            .limit(limit)
        )
        return list((await self.session.scalars(stmt)).all())

    async def set_status(self, job: Job, status: JobStatus) -> None:
        job.status = status.value

    async def add_usage(self, job: Job, *, tokens: int, cost_usd: float) -> None:
        job.tokens_used = (job.tokens_used or 0) + tokens
        job.cost_usd = (job.cost_usd or 0.0) + cost_usd
