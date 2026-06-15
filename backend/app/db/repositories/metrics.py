from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select

from app.db.repositories.base import SQLAlchemyRepository
from app.models.metric import Metric
from app.schemas.enums import MetricScope


class MetricRepo(SQLAlchemyRepository[Metric]):
    model = Metric

    async def record(
        self,
        *,
        job_id: str,
        name: str,
        scope: MetricScope = MetricScope.JOB,
        value_num: float | None = None,
        value_json: Any | None = None,
        execution_id: str | None = None,
    ) -> Metric:
        metric = Metric(
            job_id=job_id,
            execution_id=execution_id,
            scope=scope.value,
            name=name,
            value_num=value_num,
            value_json=json.dumps(value_json) if value_json is not None else None,
        )
        return await self.add(metric)

    async def list_for_job(self, job_id: str) -> list[Metric]:
        stmt = select(Metric).where(Metric.job_id == job_id).order_by(Metric.created_at.asc())
        return list((await self.session.scalars(stmt)).all())
