from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator

import pytest


@pytest.fixture()
def test_app(monkeypatch: pytest.MonkeyPatch) -> Iterator[object]:
    """Build a fresh FastAPI app backed by a temporary SQLite file."""
    tmpdir = tempfile.mkdtemp(prefix="autofix-test-")
    db_path = os.path.join(tmpdir, "test.db")

    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
    monkeypatch.setenv("QUEUE_BACKEND", "memory")
    monkeypatch.setenv("LOG_FORMAT", "console")
    monkeypatch.setenv("WORKER_CONCURRENCY", "1")

    import app.core.config as config

    config.get_settings.cache_clear()

    from app.main import create_app

    yield create_app()

    config.get_settings.cache_clear()
