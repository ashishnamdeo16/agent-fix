"""Small, dependency-free helpers used across the backend."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime


def new_id() -> str:
    """Return a new UUID4 string used for all primary keys."""
    return str(uuid.uuid4())


def utc_now() -> datetime:
    return datetime.now(UTC)


def now_iso() -> str:
    """UTC ISO-8601 timestamp with second precision (portable across SQLite/PG)."""
    return utc_now().isoformat()


def truncate(text: str | None, limit: int = 4000) -> str | None:
    """Truncate long strings for storage in summary columns."""
    if text is None:
        return None
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n... [truncated {len(text) - limit} chars]"
