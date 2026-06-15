"""RepositoryManager: validates intake and creates/links Repository rows."""

from __future__ import annotations

from app.core.config import Settings
from app.core.security import RepoCoordinates, validate_and_parse_repo_url
from app.db.repositories.uow import UnitOfWork


class RepositoryManager:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def validate(self, repo_url: str) -> RepoCoordinates:
        """Apply intake guardrails and return normalized coordinates."""
        return validate_and_parse_repo_url(
            repo_url, allowed_hosts=self._settings.allowed_hosts
        )

    async def get_or_create(self, uow: UnitOfWork, coords: RepoCoordinates) -> str:
        """Upsert the repository by canonical URL; return its id."""
        repo = await uow.repositories.upsert_by_url(
            url=coords.url, host=coords.host, owner=coords.owner, name=coords.name
        )
        await uow.flush()
        return repo.id
