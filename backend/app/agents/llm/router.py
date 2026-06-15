"""LLM router: selects a client per agent role.

The multi-agent architecture allows a different provider/model per role; the MVP
defaults every role to the configured provider but with per-role model overrides
(``LLM_PLANNER_MODEL`` etc.). When no API key is present for the provider, the
router falls back to the offline ``StubLLMClient`` so the system still runs.
"""

from __future__ import annotations

from app.agents.llm.base import LLMClient
from app.agents.llm.providers import LangChainLLMClient
from app.agents.llm.stub import StubLLMClient
from app.core.config import Settings
from app.core.logging import get_logger
from app.schemas.enums import AgentRole

log = get_logger(__name__)

# Map each role to the settings key holding its model override.
_ROLE_MODEL_KEY = {
    AgentRole.PLANNER: "planner",
    AgentRole.DEBUG: "debug",
    AgentRole.PATCH: "patch",
    AgentRole.CRITIC: "critic",
    AgentRole.RETRY: "retry",
}


class LLMRouter:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._offline = settings.api_key_for_provider() is None
        self._clients: dict[AgentRole, LLMClient] = {}
        if self._offline:
            log.warning(
                "llm.offline",
                provider=settings.llm_default_provider,
                reason="no API key configured; using offline stub",
            )

    @property
    def offline(self) -> bool:
        return self._offline

    def for_role(self, role: AgentRole) -> LLMClient:
        if role not in self._clients:
            self._clients[role] = self._build(role)
        return self._clients[role]

    def _build(self, role: AgentRole) -> LLMClient:
        if self._offline:
            return StubLLMClient()
        model = self._settings.model_for_role(_ROLE_MODEL_KEY.get(role, ""))
        return LangChainLLMClient(
            provider=self._settings.llm_default_provider,
            model=model,
            settings=self._settings,
        )
