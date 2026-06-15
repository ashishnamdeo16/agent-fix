"""LLM client abstraction, usage accounting, and per-job budget enforcement.

Every model call returns a normalized ``LLMResponse`` carrying token usage and
estimated USD cost. The ``BudgetedLLMClient`` decorator enforces the per-job
token and USD ceilings (a hard security/cost guardrail) and reports usage so the
job row and the dashboard stay current.
"""

from __future__ import annotations

import json
import re
from collections.abc import Awaitable, Callable
from typing import Protocol, runtime_checkable

from pydantic import BaseModel

from app.core.errors import BudgetExceededError
from app.schemas.enums import AgentRole


class LLMResponse(BaseModel):
    text: str
    model: str
    provider: str
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0

    @property
    def total_tokens(self) -> int:
        return self.tokens_in + self.tokens_out


@runtime_checkable
class LLMClient(Protocol):
    provider: str
    model: str

    async def complete(
        self,
        *,
        system: str,
        prompt: str,
        role: AgentRole,
        temperature: float = 0.1,
    ) -> LLMResponse: ...


class BudgetTracker:
    """Tracks cumulative token/USD usage for a single job and enforces limits."""

    def __init__(self, *, max_tokens: int, max_usd: float) -> None:
        self.max_tokens = max_tokens
        self.max_usd = max_usd
        self.tokens_used = 0
        self.cost_usd = 0.0

    def check(self) -> None:
        if self.tokens_used >= self.max_tokens:
            raise BudgetExceededError(
                "Token budget exhausted for this job.",
                details={"tokens_used": self.tokens_used, "max_tokens": self.max_tokens},
            )
        if self.cost_usd >= self.max_usd:
            raise BudgetExceededError(
                "Cost budget exhausted for this job.",
                details={"cost_usd": round(self.cost_usd, 4), "max_usd": self.max_usd},
            )

    def add(self, response: LLMResponse) -> None:
        self.tokens_used += response.total_tokens
        self.cost_usd += response.cost_usd


UsageCallback = Callable[[LLMResponse], Awaitable[None]]


class BudgetedLLMClient:
    """Wraps an LLMClient: checks the budget before each call, accounts after."""

    def __init__(
        self,
        inner: LLMClient,
        tracker: BudgetTracker,
        *,
        on_usage: UsageCallback | None = None,
    ) -> None:
        self._inner = inner
        self._tracker = tracker
        self._on_usage = on_usage

    @property
    def provider(self) -> str:
        return self._inner.provider

    @property
    def model(self) -> str:
        return self._inner.model

    async def complete(
        self,
        *,
        system: str,
        prompt: str,
        role: AgentRole,
        temperature: float = 0.1,
    ) -> LLMResponse:
        self._tracker.check()  # fail fast if already over budget
        response = await self._inner.complete(
            system=system, prompt=prompt, role=role, temperature=temperature
        )
        self._tracker.add(response)
        if self._on_usage is not None:
            await self._on_usage(response)
        return response


# ---- JSON parsing helpers (models are prompted to emit JSON) ----

_JSON_BLOCK = re.compile(r"\{.*\}", re.DOTALL)


def extract_json(text: str) -> dict:
    """Best-effort extraction of a JSON object from a model response.

    Handles fenced code blocks and surrounding prose. Returns ``{}`` if nothing
    parseable is found so callers can fall back to defaults rather than crash.
    """
    if not text:
        return {}
    candidate = text.strip()
    if candidate.startswith("```"):
        candidate = candidate.strip("`")
        if candidate.lower().startswith("json"):
            candidate = candidate[4:]
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        pass
    match = _JSON_BLOCK.search(text)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return {}
    return {}


def parse_into(model_cls: type[BaseModel], text: str, **defaults: object) -> BaseModel:
    """Parse model JSON output into a Pydantic model, tolerating malformed output."""
    data = extract_json(text)
    if not data:
        data = dict(defaults)
    try:
        return model_cls.model_validate(data)
    except Exception:  # noqa: BLE001 - fall back to defaults on schema mismatch
        return model_cls.model_validate(defaults)
