"""Job queue abstraction.

The interface is intentionally tiny so a Redis (or SQS/Rabbit) backend can drop
in without touching producers/consumers. Payloads are small ``JobTask`` records;
the heavy state lives in the database.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from pydantic import BaseModel


class JobTask(BaseModel):
    job_id: str
    attempt: int = 0


class JobQueue(ABC):
    @abstractmethod
    async def enqueue(self, task: JobTask) -> None: ...

    @abstractmethod
    async def dequeue(self) -> JobTask:
        """Block until a task is available and return it."""

    @abstractmethod
    async def task_done(self) -> None:
        """Mark the most recently dequeued task as processed."""

    @abstractmethod
    async def depth(self) -> int: ...

    async def close(self) -> None:  # optional override
        return None
