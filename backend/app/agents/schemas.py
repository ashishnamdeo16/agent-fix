"""Structured inputs/outputs for the agent roles.

These Pydantic models are the contracts between the LLM-backed roles and the
graph. Keeping them explicit (rather than passing raw text around) makes the
workflow inspectable, testable, and replayable, and lets us swap a model for a
role without changing the graph.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class StructuredFailure(BaseModel):
    """A single normalized test failure (output of the Failure Summarizer)."""

    test_name: str
    file: str | None = None
    error_type: str | None = None
    message: str | None = None
    snippet: str | None = None


class RootCause(BaseModel):
    """A hypothesis about why tests fail (output of the Debug/Root-Cause role)."""

    summary: str
    suspected_files: list[str] = Field(default_factory=list)
    hypothesis: str = ""
    confidence: float = 0.5


class FixPlan(BaseModel):
    """A concrete plan to address the root cause (output of the Planner)."""

    approach: str
    steps: list[str] = Field(default_factory=list)
    target_files: list[str] = Field(default_factory=list)


class PatchCandidate(BaseModel):
    """A candidate unified diff (output of the Patch role)."""

    diff: str
    rationale: str = ""
    target_files: list[str] = Field(default_factory=list)


class CriticVerdict(BaseModel):
    """Review of a candidate patch (output of the Critic)."""

    approved: bool
    score: float = 0.0
    reasons: str = ""
    concerns: list[str] = Field(default_factory=list)


class RetryDecision(BaseModel):
    """Next strategy after a failed iteration (output of the Retry Planner)."""

    should_continue: bool
    strategy: str = "refine"  # refine | broaden_context | change_approach | revert
    guidance: str = ""
