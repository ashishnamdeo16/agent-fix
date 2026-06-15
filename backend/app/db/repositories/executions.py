from __future__ import annotations

from sqlalchemy import select

from app.db.repositories.base import SQLAlchemyRepository
from app.models.execution import Execution


class ExecutionRepo(SQLAlchemyRepository[Execution]):
    model = Execution

    async def list_for_job(self, job_id: str) -> list[Execution]:
        stmt = (
            select(Execution)
            .where(Execution.job_id == job_id)
            .order_by(Execution.iteration.asc())
        )
        return list((await self.session.scalars(stmt)).all())
