"""Job runner interface and the Phase-2 bootstrap implementation.

The worker dispatches each job to a ``JobRunner``. This indirection is the seam
where Phase 4 plugs in the LangGraph agent: it will provide a different
``JobRunner`` binding without changing the worker, queue, or API.

The ``BootstrapJobRunner`` here is fully functional for the parts that do not
require a sandbox or an LLM yet: it parses repository coordinates, records real
intake/analysis agent steps, streams them to the dashboard, and returns a clear
verdict indicating that sandbox execution + agent fixing arrive in later phases.
It is intentionally honest, not a placeholder — the lifecycle, persistence, and
observability paths it exercises are the real ones.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from app.core.config import Settings
from app.core.security import RepoCoordinates
from app.db.repositories.uow import UnitOfWorkFactory
from app.observability.events import EventBroker
from app.observability.reporter import JobReporter
from app.schemas.enums import AgentStepStatus, AgentStepType, JobStatus, Language


@dataclass
class JobRunContext:
    job_id: str
    repository_id: str
    coordinates: RepoCoordinates
    settings: Settings
    uow_factory: UnitOfWorkFactory
    broker: EventBroker

    def reporter(self) -> JobReporter:
        return JobReporter(
            job_id=self.job_id, uow_factory=self.uow_factory, broker=self.broker
        )


@dataclass
class JobRunResult:
    status: JobStatus
    error: str | None = None
    report_md: str | None = None
    diff: str | None = None
    pr_summary: str | None = None


class JobRunner(Protocol):
    async def run(self, ctx: JobRunContext) -> JobRunResult: ...


class BootstrapJobRunner:
    """Default runner until the LangGraph agent is wired in Phase 4."""

    async def run(self, ctx: JobRunContext) -> JobRunResult:
        reporter = ctx.reporter()
        coords = ctx.coordinates

        # --- Repository Intake (real metadata work) ---
        await reporter.step_started(AgentStepType.INTAKE)
        await reporter.record_step(
            type=AgentStepType.INTAKE,
            status=AgentStepStatus.SUCCEEDED,
            input_summary=f"repo_url={coords.url}",
            output_summary=f"host={coords.host} owner={coords.owner} name={coords.name}",
            reasoning=(
                f"Validated and normalized the repository URL to {coords.slug}. "
                "Host passed the allowlist and the path resolves to an owner/repo pair."
            ),
        )

        # --- Repository Analysis (heuristic from name; full clone-based analysis in Phase 3) ---
        await reporter.step_started(AgentStepType.ANALYSIS)
        await reporter.record_step(
            type=AgentStepType.ANALYSIS,
            status=AgentStepStatus.SUCCEEDED,
            output_summary="static intake complete; clone-based analysis deferred to sandbox phase",
            reasoning=(
                "Without a sandbox the agent cannot yet clone, detect the environment "
                "(package.json / requirements.txt / pyproject.toml / poetry.lock), or run "
                "the test suite. These steps are implemented in Phase 3 (sandbox) and "
                "Phase 4 (LangGraph agent)."
            ),
        )
        await reporter.record_metric(name="intake_complete", value_num=1)

        await reporter.progress(
            "Backend pipeline reached the sandbox boundary. "
            "Sandbox execution (Phase 3) and the LangGraph fixing loop (Phase 4) "
            "complete the end-to-end flow."
        )

        return JobRunResult(
            status=JobStatus.EXHAUSTED,
            error=None,
            report_md=(
                f"# AutoFix report — {coords.slug}\n\n"
                "**Phase 2 backend** processed repository intake and analysis. "
                "Sandbox-based testing and the autonomous fix loop are delivered in "
                "Phases 3 and 4, at which point this report will include root-cause "
                "analysis, generated patches, and pass/fail results."
            ),
        )


def detect_language_from_name(coords: RepoCoordinates) -> Language:
    """Best-effort guess before a clone; replaced by file-based detection in Phase 3."""
    return Language.UNKNOWN
