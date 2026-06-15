"""Composition root.

Builds and wires every component once, exposes them to the app, and manages
startup/shutdown. Keeping construction here (instead of scattered globals) makes
the dependency graph explicit and the components easy to swap in tests and in
later phases (e.g. replace ``BootstrapJobRunner`` with the LangGraph runner).
"""

from __future__ import annotations

from app.agents.runner import LangGraphJobRunner
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging, get_logger
from app.db.base import Database
from app.db.repositories.uow import UnitOfWorkFactory
from app.observability.events import EventBroker
from app.queue.base import JobQueue
from app.queue.factory import build_queue
from app.sandbox.base import SandboxManager
from app.sandbox.factory import build_sandbox_manager
from app.services.job_orchestrator import JobOrchestrator
from app.services.repository_manager import RepositoryManager
from app.services.runner import JobRunner
from app.services.worker import Worker

log = get_logger(__name__)


class Container:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings: Settings = settings or get_settings()
        configure_logging(self.settings)

        self.db = Database(self.settings)
        self.uow_factory = UnitOfWorkFactory(self.db)
        self.broker = EventBroker()
        self.queue: JobQueue = build_queue(self.settings)
        self.sandbox: SandboxManager = build_sandbox_manager(self.settings)
        self.repository_manager = RepositoryManager(self.settings)

        # LangGraph-backed agent workflow (Phase 4).
        self.runner: JobRunner = LangGraphJobRunner(sandbox=self.sandbox)

        self.orchestrator = JobOrchestrator(
            settings=self.settings,
            uow_factory=self.uow_factory,
            queue=self.queue,
            repository_manager=self.repository_manager,
        )
        self.worker = Worker(
            settings=self.settings,
            queue=self.queue,
            uow_factory=self.uow_factory,
            broker=self.broker,
            runner=self.runner,
            repository_manager=self.repository_manager,
        )

    async def startup(self) -> None:
        await self.db.create_all()
        await self._reap_orphan_sandboxes()
        self.worker.start()
        log.info("container.startup.complete", env=self.settings.app_env)

    async def _reap_orphan_sandboxes(self) -> None:
        """Best-effort cleanup of leftover containers from a prior crash.

        Never fails startup if Docker is unavailable (Phases 1-2 run without it).
        """
        try:
            removed = await self.sandbox.reap_orphans()
            if removed:
                log.info("container.reaped_orphans", count=removed)
        except Exception as exc:  # noqa: BLE001
            log.info("container.reap_skipped", reason=str(exc))

    async def shutdown(self) -> None:
        await self.worker.stop()
        await self.queue.close()
        await self.db.dispose()
        log.info("container.shutdown.complete")
