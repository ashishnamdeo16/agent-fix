"""Lightweight span timing for agent steps and service operations.

Wraps a block, logs start/finish with duration, and returns elapsed
milliseconds. Kept dependency-light; OpenTelemetry exporters can be attached
later without changing call sites.
"""

from __future__ import annotations

import time
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager

from app.core.logging import get_logger

log = get_logger("trace")


class Timer:
    def __init__(self) -> None:
        self._start = time.perf_counter()

    @property
    def elapsed_ms(self) -> int:
        return int((time.perf_counter() - self._start) * 1000)


@contextmanager
def span(name: str, **fields: object) -> Iterator[Timer]:
    timer = Timer()
    log.debug("span.start", span=name, **fields)
    try:
        yield timer
    finally:
        log.info("span.end", span=name, duration_ms=timer.elapsed_ms, **fields)


@asynccontextmanager
async def aspan(name: str, **fields: object) -> AsyncIterator[Timer]:
    timer = Timer()
    log.debug("span.start", span=name, **fields)
    try:
        yield timer
    finally:
        log.info("span.end", span=name, duration_ms=timer.elapsed_ms, **fields)
