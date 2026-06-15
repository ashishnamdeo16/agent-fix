from __future__ import annotations

import pytest

from app.agents.llm.base import (
    BudgetedLLMClient,
    BudgetTracker,
    LLMResponse,
    extract_json,
    parse_into,
)
from app.agents.schemas import CriticVerdict
from app.core.errors import BudgetExceededError
from app.schemas.enums import AgentRole


class _FakeLLM:
    provider = "fake"
    model = "fake"

    def __init__(self, tokens: int) -> None:
        self._tokens = tokens

    async def complete(self, *, system, prompt, role, temperature=0.1) -> LLMResponse:
        return LLMResponse(
            text="{}", model=self.model, provider=self.provider,
            tokens_in=self._tokens, tokens_out=self._tokens, cost_usd=0.01,
        )


async def test_budget_blocks_when_tokens_exhausted() -> None:
    tracker = BudgetTracker(max_tokens=100, max_usd=10.0)
    client = BudgetedLLMClient(_FakeLLM(tokens=60), tracker)

    # First call: 120 tokens total -> tracker now over the 100 limit.
    await client.complete(system="s", prompt="p", role=AgentRole.PATCH)
    assert tracker.tokens_used == 120

    # Next call must fail fast.
    with pytest.raises(BudgetExceededError):
        await client.complete(system="s", prompt="p", role=AgentRole.PATCH)


async def test_budget_blocks_when_cost_exhausted() -> None:
    tracker = BudgetTracker(max_tokens=10_000, max_usd=0.005)
    client = BudgetedLLMClient(_FakeLLM(tokens=1), tracker)
    await client.complete(system="s", prompt="p", role=AgentRole.PATCH)  # cost 0.01 > 0.005
    with pytest.raises(BudgetExceededError):
        await client.complete(system="s", prompt="p", role=AgentRole.PATCH)


def test_extract_json_from_fenced_block() -> None:
    text = "Here you go:\n```json\n{\"approved\": true, \"score\": 0.9}\n```"
    data = extract_json(text)
    assert data["approved"] is True
    assert data["score"] == 0.9


def test_extract_json_from_prose() -> None:
    text = 'noise {"approved": false, "reasons": "bad"} trailing'
    data = extract_json(text)
    assert data["approved"] is False


def test_parse_into_falls_back_on_garbage() -> None:
    verdict = parse_into(CriticVerdict, "not json at all", approved=False, reasons="x")
    assert isinstance(verdict, CriticVerdict)
    assert verdict.approved is False
