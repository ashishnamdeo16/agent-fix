"""Async database engine, session factory, and lifecycle helpers.

SQLite (aiosqlite) for the MVP. The same code runs on PostgreSQL by changing
``DATABASE_URL`` to an ``asyncpg`` URL — no model or repository changes needed.
For SQLite we enable foreign-key enforcement and WAL for better concurrency.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings
from app.core.logging import get_logger

log = get_logger(__name__)


class Database:
    """Owns the async engine and session factory for the app lifetime."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._ensure_sqlite_dir(settings.database_url)
        self.engine: AsyncEngine = create_async_engine(
            settings.database_url,
            echo=False,
            pool_pre_ping=True,
            future=True,
        )
        self._maybe_enable_sqlite_pragmas()
        self.session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
            bind=self.engine, expire_on_commit=False, class_=AsyncSession
        )

    @staticmethod
    def _ensure_sqlite_dir(url: str) -> None:
        if url.startswith("sqlite") and ":///" in url:
            path = url.split(":///", 1)[1]
            if path and path != ":memory:":
                directory = os.path.dirname(path)
                if directory:
                    os.makedirs(directory, exist_ok=True)

    def _maybe_enable_sqlite_pragmas(self) -> None:
        if not self.engine.url.get_backend_name().startswith("sqlite"):
            return

        @event.listens_for(self.engine.sync_engine, "connect")
        def _set_sqlite_pragma(dbapi_conn, _record):  # type: ignore[no-untyped-def]
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.close()

    async def create_all(self) -> None:
        """Create tables from ORM metadata (MVP migration strategy).

        For production, Alembic migrations live in ``app/db/migrations``; this
        ``create_all`` keeps local development frictionless.
        """
        from app.models.registry import Base  # local import to ensure registration

        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        log.info("db.create_all.done")

    async def healthcheck(self) -> bool:
        async with self.engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        """Transactional session scope: commit on success, rollback on error."""
        async with self.session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    async def dispose(self) -> None:
        await self.engine.dispose()
