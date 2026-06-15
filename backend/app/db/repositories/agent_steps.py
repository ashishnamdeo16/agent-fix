from __future__ import annotations

from sqlalchemy import func, select

from app.db.repositories.base import SQLAlchemyRepository
from app.models.agent_step import AgentStep


class AgentStepRepo(SQLAlchemyRepository[AgentStep]):
    model = AgentStep

    async def list_for_job(self, job_id: str) -> list[AgentStep]:
        stmt = (
            select(AgentStep)
            .where(AgentStep.job_id == job_id)
            .order_by(AgentStep.seq.asc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def next_seq(self, job_id: str) -> int:
        stmt = select(func.coalesce(func.max(AgentStep.seq), 0)).where(
            AgentStep.job_id == job_id
        )
        current = int((await self.session.scalar(stmt)) or 0)
        return current + 1
