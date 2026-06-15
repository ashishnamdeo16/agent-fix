"""Repository endpoints (read-side)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_container
from app.container import Container
from app.core.errors import NotFoundError
from app.schemas.repositories import RepositoryOut

router = APIRouter(prefix="/repositories", tags=["repositories"])


@router.get("", response_model=dict)
async def list_repositories(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    container: Container = Depends(get_container),
) -> dict:
    async with container.uow_factory() as uow:
        repos = await uow.repositories.list(limit=limit, offset=offset)
        total = await uow.repositories.count()
        return {
            "items": [RepositoryOut.model_validate(r).model_dump() for r in repos],
            "total": total,
            "limit": limit,
            "offset": offset,
        }


@router.get("/{repository_id}", response_model=RepositoryOut)
async def get_repository(
    repository_id: str,
    container: Container = Depends(get_container),
) -> RepositoryOut:
    async with container.uow_factory() as uow:
        repo = await uow.repositories.get(repository_id)
        if repo is None:
            raise NotFoundError("Repository not found.", details={"id": repository_id})
        return RepositoryOut.model_validate(repo)
