from __future__ import annotations

from sqlalchemy import select

from app.db.repositories.base import SQLAlchemyRepository
from app.models.repository import Repository


class RepositoryRepo(SQLAlchemyRepository[Repository]):
    model = Repository

    async def get_by_url(self, url: str) -> Repository | None:
        stmt = select(Repository).where(Repository.url == url)
        return (await self.session.scalars(stmt)).first()

    async def upsert_by_url(self, *, url: str, host: str, owner: str, name: str) -> Repository:
        existing = await self.get_by_url(url)
        if existing:
            return existing
        repo = Repository(url=url, host=host, owner=owner, name=name)
        return await self.add(repo)
