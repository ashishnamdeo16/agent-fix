"""Unit of Work: bundles every repository under a single transactional session.

Services depend on this façade rather than on individual repositories or the
session directly, which keeps transaction boundaries explicit and testable.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Database
from app.db.repositories.agent_steps import AgentStepRepo
from app.db.repositories.executions import ExecutionRepo
from app.db.repositories.jobs import JobRepo
from app.db.repositories.metrics import MetricRepo
from app.db.repositories.patches import PatchRepo
from app.db.repositories.repositories import RepositoryRepo


class UnitOfWork:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repositories = RepositoryRepo(session)
        self.jobs = JobRepo(session)
        self.executions = ExecutionRepo(session)
        self.steps = AgentStepRepo(session)
        self.patches = PatchRepo(session)
        self.metrics = MetricRepo(session)

    async def flush(self) -> None:
        await self.session.flush()

    async def commit(self) -> None:
        await self.session.commit()


class UnitOfWorkFactory:
    """Creates UoW scopes; commit on success, rollback on error."""

    def __init__(self, db: Database) -> None:
        self._db = db

    @asynccontextmanager
    async def __call__(self) -> AsyncIterator[UnitOfWork]:
        async with self._db.session() as session:
            yield UnitOfWork(session)
