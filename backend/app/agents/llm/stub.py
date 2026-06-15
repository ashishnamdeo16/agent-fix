"""Offline LLM clients.

``StubLLMClient`` keeps the whole pipeline runnable with **no API key and no
network** — essential for the "free to operate locally" goal, CI, and demos. It
returns schema-valid JSON per role so the graph progresses, but it does not
invent real code fixes (it proposes an empty patch), so a job will honestly end
EXHAUSTED unless a real model is configured.

``ScriptedLLMClient`` returns canned responses keyed by role, used in tests to
drive the full resolve loop deterministically.
"""

from __future__ import annotations

import json

from app.agents.llm.base import LLMResponse
from app.schemas.enums import AgentRole


def _approx_tokens(*parts: str) -> int:
    return max(1, sum(len(p) for p in parts) // 4)


class StubLLMClient:
    provider = "stub"
    model = "offline-stub"

    async def complete(
        self,
        *,
        system: str,
        prompt: str,
        role: AgentRole,
        temperature: float = 0.1,
    ) -> LLMResponse:
        payload = self._payload(role)
        return LLMResponse(
            text=json.dumps(payload),
            model=self.model,
            provider=self.provider,
            tokens_in=_approx_tokens(system, prompt),
            tokens_out=_approx_tokens(json.dumps(payload)),
            cost_usd=0.0,
        )

    @staticmethod
    def _payload(role: AgentRole) -> dict:
        if role == AgentRole.DEBUG:
            return {
                "summary": "Offline stub: unable to analyze without a configured model.",
                "suspected_files": [],
                "hypothesis": "A model is required to diagnose the failure.",
                "confidence": 0.0,
            }
        if role == AgentRole.PLANNER:
            return {
                "approach": "No-op (offline).",
                "steps": ["Configure an LLM provider to generate real fixes."],
                "target_files": [],
            }
        if role == AgentRole.PATCH:
            return {"diff": "", "rationale": "Offline stub produces no patch.", "target_files": []}
        if role == AgentRole.CRITIC:
            return {
                "approved": False,
                "score": 0.0,
                "reasons": "Empty patch from offline stub.",
                "concerns": ["no-model"],
            }
        if role == AgentRole.RETRY:
            return {"should_continue": False, "strategy": "revert",
                    "guidance": "Stop: no model configured."}
        # Failure summarizer (DEBUG reused) / default
        return {"failures": []}


class ScriptedLLMClient:
    """Deterministic client for tests: maps each role to a JSON string."""

    provider = "scripted"
    model = "scripted"

    def __init__(self, responses: dict[AgentRole, str]) -> None:
        self._responses = responses
        self.calls: list[AgentRole] = []

    async def complete(
        self,
        *,
        system: str,
        prompt: str,
        role: AgentRole,
        temperature: float = 0.1,
    ) -> LLMResponse:
        self.calls.append(role)
        text = self._responses.get(role, "{}")
        return LLMResponse(
            text=text,
            model=self.model,
            provider=self.provider,
            tokens_in=_approx_tokens(prompt),
            tokens_out=_approx_tokens(text),
            cost_usd=0.0,
        )
