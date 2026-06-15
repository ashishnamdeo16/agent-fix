from __future__ import annotations

from sqlalchemy import Float, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, gen_id, gen_ts


class Metric(Base):
    __tablename__ = "metrics"
    __table_args__ = (
        Index("idx_metrics_job_name", "job_id", "name"),
        Index("idx_metrics_scope", "scope"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True, default=gen_id)
    job_id: Mapped[str] = mapped_column(String, ForeignKey("jobs.id", ondelete="CASCADE"))
    execution_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("executions.id", ondelete="CASCADE"), nullable=True
    )
    scope: Mapped[str] = mapped_column(String)
    name: Mapped[str] = mapped_column(String)
    value_num: Mapped[float | None] = mapped_column(Float, nullable=True)
    value_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String, default=gen_ts)
