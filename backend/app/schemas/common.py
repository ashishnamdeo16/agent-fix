"""Shared Pydantic base config and small reusable response models."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class ORMModel(BaseModel):
    """Base for DTOs that are populated from ORM objects."""

    model_config = ConfigDict(from_attributes=True)


class Page(ORMModel):
    total: int
    limit: int
    offset: int
