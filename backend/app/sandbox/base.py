"""SandboxManager interface.

The agent depends only on this abstraction, never on Docker directly, so the
runtime backend can be swapped (Docker now; gVisor/Firecracker microVMs later —
see docs/DEPLOYMENT.md) and tests can supply a fake.

Required spec methods: create_sandbox, run_tests, apply_patch, collect_logs,
destroy_sandbox. The extra methods (clone/detect/install/offline/diff/revert)
support the full LangGraph workflow.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from app.core.config import Settings
from app.sandbox.models import (
    CommandResult,
    EnvDetection,
    PatchApplyResult,
    SandboxConfig,
    SandboxHandle,
    TestSummary,
)
from app.schemas.enums import Language

SANDBOX_LABEL = "autofix.sandbox"
SANDBOX_ID_LABEL = "autofix.sandbox_id"


def config_for_language(settings: Settings, language: Language) -> SandboxConfig:
    image = (
        settings.sandbox_node_image
        if language == Language.NODE
        else settings.sandbox_python_image
    )
    return SandboxConfig(
        image=image,
        language=language,
        cpu_limit=settings.sandbox_cpu_limit,
        memory_limit=settings.sandbox_memory_limit,
        pids_limit=settings.sandbox_pids_limit,
        setup_timeout_seconds=settings.sandbox_setup_timeout_seconds,
        test_timeout_seconds=settings.sandbox_test_timeout_seconds,
        offline_for_tests=settings.sandbox_network == "none",
    )


class SandboxManager(ABC):
    @abstractmethod
    async def create_sandbox(
        self, *, sandbox_id: str, language: Language
    ) -> SandboxHandle: ...

    @abstractmethod
    async def clone_repo(
        self, handle: SandboxHandle, url: str, *, commit: str | None = None
    ) -> CommandResult: ...

    @abstractmethod
    async def detect_environment(self, handle: SandboxHandle) -> EnvDetection: ...

    @abstractmethod
    async def install_dependencies(
        self, handle: SandboxHandle, env: EnvDetection
    ) -> CommandResult: ...

    @abstractmethod
    async def go_offline(self, handle: SandboxHandle) -> None: ...

    @abstractmethod
    async def run_tests(self, handle: SandboxHandle, env: EnvDetection) -> TestSummary: ...

    @abstractmethod
    async def apply_patch(self, handle: SandboxHandle, diff: str) -> PatchApplyResult: ...

    @abstractmethod
    async def read_files(
        self, handle: SandboxHandle, paths: list[str], *, max_bytes: int = 16000
    ) -> dict[str, str]:
        """Read repo files (relative paths) for LLM context; missing files omitted."""

    @abstractmethod
    async def get_diff(self, handle: SandboxHandle) -> str: ...

    @abstractmethod
    async def revert(self, handle: SandboxHandle) -> CommandResult: ...

    @abstractmethod
    async def collect_logs(self, handle: SandboxHandle) -> str: ...

    @abstractmethod
    async def destroy_sandbox(self, handle: SandboxHandle) -> None: ...

    @abstractmethod
    async def reap_orphans(self) -> int: ...

    @asynccontextmanager
    async def session(
        self, *, sandbox_id: str, language: Language
    ) -> AsyncIterator[SandboxHandle]:
        """Create a sandbox and guarantee cleanup on exit."""
        handle = await self.create_sandbox(sandbox_id=sandbox_id, language=language)
        try:
            yield handle
        finally:
            await self.destroy_sandbox(handle)
