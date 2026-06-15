"""In-memory queue backed by ``asyncio.Queue`` for single-process MVP."""

from __future__ import annotations

import asyncio

from app.queue.base import JobQueue, JobTask


class InMemoryJobQueue(JobQueue):
    def __init__(self) -> None:
        self._queue: asyncio.Queue[JobTask] = asyncio.Queue()

    async def enqueue(self, task: JobTask) -> None:
        await self._queue.put(task)

    async def dequeue(self) -> JobTask:
        return await self._queue.get()

    async def task_done(self) -> None:
        self._queue.task_done()

    async def depth(self) -> int:
        return self._queue.qsize()
