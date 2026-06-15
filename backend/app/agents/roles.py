"""Multi-agent roles.

Each role is a thin class over an ``LLMClient`` that builds a prompt, calls the
model, and parses the response into a typed schema. Roles are independent so a
later phase can give each its own model or run them concurrently — the graph
only depends on these interfaces.

Roles map to the required LLM features:
  * FailureSummarizer  -> Failure Summarizer
  * Debugger           -> Root Cause Analyzer
  * Planner            -> Fix Planning / Retry Planner input
  * PatchGenerator     -> Patch Generator
  * Critic             -> Patch Critic
  * RetryPlanner       -> Retry Planner
"""

from __future__ import annotations

import json

from app.agents.llm.base import LLMClient, LLMResponse, extract_json, parse_into
from app.agents.prompts import templates as t
from app.agents.schemas import (
    CriticVerdict,
    FixPlan,
    PatchCandidate,
    RetryDecision,
    RootCause,
    StructuredFailure,
)
from app.schemas.enums import AgentRole


class RoleResult:
    """Bundles a parsed output with the raw LLM response (for step tracking)."""

    __slots__ = ("value", "response")

    def __init__(self, value: object, response: LLMResponse) -> None:
        self.value = value
        self.response = response


class FailureSummarizer:
    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm

    async def summarize(
        self, *, test_command: str, logs: str
    ) -> tuple[list[StructuredFailure], LLMResponse]:
        resp = await self._llm.complete(
            system=t.FAILURE_SUMMARIZER_SYSTEM,
            prompt=t.failure_summarizer_prompt(test_command, logs),
            role=AgentRole.DEBUG,
        )
        data = extract_json(resp.text)
        failures = []
        for item in data.get("failures", []) or []:
            try:
                failures.append(StructuredFailure.model_validate(item))
            except Exception:  # noqa: BLE001, S112 - skip malformed failure entries
                continue
        return failures, resp


class Debugger:
    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm

    async def analyze(
        self, *, failures: list[StructuredFailure], repo_context: str
    ) -> tuple[RootCause, LLMResponse]:
        failures_json = json.dumps([f.model_dump() for f in failures])[:6000]
        resp = await self._llm.complete(
            system=t.ROOT_CAUSE_SYSTEM,
            prompt=t.root_cause_prompt(failures_json, repo_context),
            role=AgentRole.DEBUG,
        )
        rc = parse_into(
            RootCause, resp.text, summary="Unknown", hypothesis="", confidence=0.0
        )
        return rc, resp  # type: ignore[return-value]


class Planner:
    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm

    async def plan(
        self, *, root_cause: RootCause, retry_guidance: str | None
    ) -> tuple[FixPlan, LLMResponse]:
        resp = await self._llm.complete(
            system=t.PLANNER_SYSTEM,
            prompt=t.planner_prompt(json.dumps(root_cause.model_dump()), retry_guidance),
            role=AgentRole.PLANNER,
        )
        plan = parse_into(FixPlan, resp.text, approach="", steps=[], target_files=[])
        return plan, resp  # type: ignore[return-value]


class PatchGenerator:
    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm

    async def generate(
        self, *, plan: FixPlan, file_contents: str, retry_guidance: str | None
    ) -> tuple[PatchCandidate, LLMResponse]:
        resp = await self._llm.complete(
            system=t.PATCH_SYSTEM,
            prompt=t.patch_prompt(json.dumps(plan.model_dump()), file_contents, retry_guidance),
            role=AgentRole.PATCH,
        )
        patch = parse_into(PatchCandidate, resp.text, diff="", rationale="", target_files=[])
        return patch, resp  # type: ignore[return-value]


class Critic:
    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm

    async def review(self, *, plan: FixPlan, diff: str) -> tuple[CriticVerdict, LLMResponse]:
        resp = await self._llm.complete(
            system=t.CRITIC_SYSTEM,
            prompt=t.critic_prompt(json.dumps(plan.model_dump()), diff),
            role=AgentRole.CRITIC,
        )
        verdict = parse_into(
            CriticVerdict, resp.text, approved=False, score=0.0, reasons="unparseable"
        )
        return verdict, resp  # type: ignore[return-value]


class RetryPlanner:
    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm

    async def next_strategy(
        self, *, history: str, latest_logs: str
    ) -> tuple[RetryDecision, LLMResponse]:
        resp = await self._llm.complete(
            system=t.RETRY_SYSTEM,
            prompt=t.retry_prompt(history, latest_logs),
            role=AgentRole.RETRY,
        )
        decision = parse_into(
            RetryDecision, resp.text, should_continue=True, strategy="refine", guidance=""
        )
        return decision, resp  # type: ignore[return-value]


class RoleSet:
    """All roles bound to a budgeted LLM client (or per-role clients)."""

    def __init__(
        self,
        *,
        summarizer: LLMClient,
        debugger: LLMClient,
        planner: LLMClient,
        patcher: LLMClient,
        critic: LLMClient,
        retry: LLMClient,
    ) -> None:
        self.summarizer = FailureSummarizer(summarizer)
        self.debugger = Debugger(debugger)
        self.planner = Planner(planner)
        self.patcher = PatchGenerator(patcher)
        self.critic = Critic(critic)
        self.retry = RetryPlanner(retry)
