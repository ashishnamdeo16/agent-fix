"""Application configuration loaded from environment / ``.env``.

All knobs documented in ``.env.example``. Settings are read once and cached so
the rest of the app depends on an immutable, validated object.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ProviderName = Literal["gemini", "openai", "anthropic", "openrouter"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ---- App ----
    app_env: Literal["local", "staging", "production"] = "local"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"
    log_format: Literal["json", "console"] = "json"

    # ---- Database ----
    database_url: str = "sqlite+aiosqlite:///./data/autofix.db"

    # ---- Queue ----
    queue_backend: Literal["memory", "redis"] = "memory"
    redis_url: str = "redis://localhost:6379/0"
    worker_concurrency: int = 2

    # ---- LLM routing ----
    llm_default_provider: ProviderName = "gemini"
    llm_default_model: str = "gemini-2.0-flash"
    llm_planner_model: str | None = None
    llm_debug_model: str | None = None
    llm_patch_model: str | None = None
    llm_critic_model: str | None = None

    gemini_api_key: str | None = None
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None
    openrouter_api_key: str | None = None

    # ---- Cost & token guardrails ----
    max_tokens_per_job: int = 200_000
    max_usd_per_job: float = 0.50
    llm_timeout_seconds: int = 120

    # ---- Agent loop guardrails ----
    max_retries: int = 5
    agent_step_timeout_seconds: int = 180
    job_deadline_seconds: int = 1800

    # ---- Sandbox ----
    sandbox_runtime: Literal["docker"] = "docker"
    sandbox_cpu_limit: float = 1.0
    sandbox_memory_limit: str = "2g"
    sandbox_pids_limit: int = 256
    sandbox_test_timeout_seconds: int = 300
    sandbox_setup_timeout_seconds: int = 600
    sandbox_network: Literal["none", "bridge"] = "none"
    sandbox_workspace_dir: str = "./workspaces"
    sandbox_python_image: str = "autofix/sandbox-python:latest"
    sandbox_node_image: str = "autofix/sandbox-node:latest"

    # ---- Repository intake guardrails ----
    repo_max_size_mb: int = 500
    repo_clone_timeout_seconds: int = 180
    repo_allowed_hosts: str = "github.com"

    @property
    def allowed_hosts(self) -> list[str]:
        return [h.strip().lower() for h in self.repo_allowed_hosts.split(",") if h.strip()]

    def model_for_role(self, role: str) -> str:
        """Resolve the model name for an agent role, falling back to the default."""
        override = getattr(self, f"llm_{role}_model", None)
        return override or self.llm_default_model

    def api_key_for_provider(self, provider: ProviderName | None = None) -> str | None:
        provider = provider or self.llm_default_provider
        return getattr(self, f"{provider}_api_key", None)

    @field_validator("max_usd_per_job")
    @classmethod
    def _positive_budget(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("max_usd_per_job must be > 0")
        return v


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
