"""Repository DTOs."""

from __future__ import annotations

from app.schemas.common import ORMModel
from app.schemas.enums import Language


class RepositoryOut(ORMModel):
    id: str
    url: str
    host: str
    owner: str | None
    name: str | None
    default_branch: str | None
    language: Language
    size_mb: float | None
    created_at: str
    updated_at: str
