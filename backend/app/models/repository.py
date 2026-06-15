from __future__ import annotations

from sqlalchemy import Float, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, gen_id, gen_ts
from app.schemas.enums import Language


class Repository(Base):
    __tablename__ = "repositories"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=gen_id)
    url: Mapped[str] = mapped_column(String, unique=True, index=True)
    host: Mapped[str] = mapped_column(String)
    owner: Mapped[str | None] = mapped_column(String, nullable=True)
    name: Mapped[str | None] = mapped_column(String, nullable=True)
    default_branch: Mapped[str | None] = mapped_column(String, nullable=True)
    language: Mapped[str] = mapped_column(String, default=Language.UNKNOWN.value)
    size_mb: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[str] = mapped_column(String, default=gen_ts)
    updated_at: Mapped[str] = mapped_column(String, default=gen_ts, onupdate=gen_ts)
