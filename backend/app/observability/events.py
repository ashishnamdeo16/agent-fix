"""In-process event broker for live job updates (SSE fan-out).

Each job has a set of subscriber queues plus a bounded history ring buffer so a
client that connects mid-job immediately receives recent events (replay) before
streaming live ones. In production this is replaced by Redis pub/sub (same
interface) so any API replica can serve any client — see docs/DEPLOYMENT.md.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict, deque
from collections.abc import AsyncIterator

from app.core.logging import get_logger
from app.schemas.events import JobEvent

log = get_logger(__name__)

_HISTORY_LIMIT = 500
_SUBSCRIBER_BUFFER = 1000


class EventBroker:
    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[JobEvent]]] = defaultdict(set)
        self._history: dict[str, deque[JobEvent]] = defaultdict(
            lambda: deque(maxlen=_HISTORY_LIMIT)
        )
        self._terminated: set[str] = set()
        self._lock = asyncio.Lock()

    async def publish(self, event: JobEvent) -> None:
        async with self._lock:
            self._history[event.job_id].append(event)
            subscribers = list(self._subscribers.get(event.job_id, set()))
        for queue in subscribers:
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                log.warning("event.subscriber_full", job_id=event.job_id)

    async def publish_status(self, job_id: str, status: object, error: str | None = None) -> None:
        value = getattr(status, "value", str(status))
        await self.publish(
            JobEvent(type="job.status", job_id=job_id, data={"status": value, "error": error})
        )

    async def publish_report(
        self,
        job_id: str,
        *,
        report_md: str | None = None,
        diff: str | None = None,
        pr_summary: str | None = None,
    ) -> None:
        await self.publish(
            JobEvent(
                type="report",
                job_id=job_id,
                data={"report_md": report_md, "diff": diff, "pr_summary": pr_summary},
            )
        )

    async def mark_terminated(self, job_id: str) -> None:
        """Signal that no further events will be published for this job."""
        async with self._lock:
            self._terminated.add(job_id)
            subscribers = list(self._subscribers.get(job_id, set()))
        # Wake subscribers so their generators can exit.
        sentinel = JobEvent(type="heartbeat", job_id=job_id, data={"_eof": True})
        for queue in subscribers:
            try:
                queue.put_nowait(sentinel)
            except asyncio.QueueFull:
                pass

    async def subscribe(self, job_id: str) -> AsyncIterator[JobEvent]:
        """Yield historical then live events for a job until it terminates."""
        queue: asyncio.Queue[JobEvent] = asyncio.Queue(maxsize=_SUBSCRIBER_BUFFER)
        async with self._lock:
            history = list(self._history.get(job_id, []))
            terminated = job_id in self._terminated
            self._subscribers[job_id].add(queue)

        try:
            for event in history:
                yield event
            if terminated:
                return
            while True:
                event = await queue.get()
                if event.data.get("_eof"):
                    return
                yield event
        finally:
            async with self._lock:
                self._subscribers[job_id].discard(queue)
                if not self._subscribers[job_id]:
                    self._subscribers.pop(job_id, None)
