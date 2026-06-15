from __future__ import annotations

from sqlalchemy import Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, gen_id, gen_ts
from app.schemas.enums import PatchStatus


class Patch(Base):
    __tablename__ = "patches"
    __table_args__ = (
        Index("idx_patches_job", "job_id"),
        Index("idx_patches_exec", "execution_id"),
        Index("idx_patches_status", "status"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True, default=gen_id)
    job_id: Mapped[str] = mapped_column(String, ForeignKey("jobs.id", ondelete="CASCADE"))
    execution_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("executions.id", ondelete="CASCADE"), nullable=True
    )
    iteration: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String, default=PatchStatus.PROPOSED.value)

    diff: Mapped[str] = mapped_column(Text)
    files_changed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    additions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    deletions: Mapped[int | None] = mapped_column(Integer, nullable=True)

    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    critic_verdict: Mapped[str | None] = mapped_column(Text, nullable=True)
    critic_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[str] = mapped_column(String, default=gen_ts)
