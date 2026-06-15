"""Queue backend selection based on configuration."""

from __future__ import annotations

from app.core.config import Settings
from app.queue.base import JobQueue
from app.queue.memory import InMemoryJobQueue


def build_queue(settings: Settings) -> JobQueue:
    if settings.queue_backend == "memory":
        return InMemoryJobQueue()
    # Redis backend is wired in for horizontal scale; see docs/DEPLOYMENT.md.
    raise NotImplementedError(
        f"Queue backend '{settings.queue_backend}' is not available in this build. "
        "Use QUEUE_BACKEND=memory for local development."
    )
