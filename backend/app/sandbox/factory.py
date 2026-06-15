"""Sandbox backend selection."""

from __future__ import annotations

from app.core.config import Settings
from app.sandbox.base import SandboxManager
from app.sandbox.docker_sandbox import DockerSandboxManager


def build_sandbox_manager(settings: Settings) -> SandboxManager:
    if settings.sandbox_runtime == "docker":
        return DockerSandboxManager(settings)
    raise NotImplementedError(
        f"Sandbox runtime '{settings.sandbox_runtime}' is not available in this build."
    )
