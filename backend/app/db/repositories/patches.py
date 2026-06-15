from __future__ import annotations

from sqlalchemy import select

from app.db.repositories.base import SQLAlchemyRepository
from app.models.patch import Patch


class PatchRepo(SQLAlchemyRepository[Patch]):
    model = Patch

    async def list_for_job(self, job_id: str) -> list[Patch]:
        stmt = (
            select(Patch)
            .where(Patch.job_id == job_id)
            .order_by(Patch.created_at.asc())
        )
        return list((await self.session.scalars(stmt)).all())
