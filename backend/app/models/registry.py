"""Import side-effect module: ensures every model is registered on ``Base``.

Import this (not individual model modules) before calling ``create_all`` so the
metadata is complete.
"""

from __future__ import annotations

from app.models.agent_step import AgentStep
from app.models.base import Base
from app.models.execution import Execution
from app.models.job import Job
from app.models.metric import Metric
from app.models.patch import Patch
from app.models.repository import Repository

__all__ = [
    "Base",
    "Repository",
    "Job",
    "Execution",
    "AgentStep",
    "Patch",
    "Metric",
]
