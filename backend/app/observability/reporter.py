"""JobReporter: the single write-path for live observability during a job.

Every agent step, metric, and progress note goes through here so persistence
(DB) and live streaming (EventBroker) stay in lockstep. Phase 4's LangGraph
nodes call these methods; Phase 2's bootstrap runner uses them too.
"""

from __future__ import annotations

from typing import Any

from app.core.utils import truncate
from app.db.repositories.uow import UnitOfWorkFactory
from app.models.agent_step import AgentStep
from app.models.execution import Execution
from app.models.patch import Patch
from app.observability.events import EventBroker
from app.schemas.enums import (
    AgentStepStatus,
    AgentStepType,
    ExecutionPhase,
    ExecutionResult,
    MetricScope,
    PatchStatus,
)
from app.schemas.events import JobEvent, JobEventType


class JobReporter:
    def __init__(
        self,
        *,
        job_id: str,
        uow_factory: UnitOfWorkFactory,
        broker: EventBroker,
    ) -> None:
        self.job_id = job_id
        self._uow_factory = uow_factory
        self._broker = broker

    async def emit(self, type: JobEventType, **data: Any) -> None:
        await self._broker.publish(JobEvent(type=type, job_id=self.job_id, data=data))

    async def log(self, message: str, **fields: Any) -> None:
        await self.emit("log", message=message, **fields)

    async def progress(self, message: str, **fields: Any) -> None:
        await self.emit("job.progress", message=message, **fields)

    async def record_step(
        self,
        *,
        type: AgentStepType,
        status: AgentStepStatus,
        role: str | None = None,
        execution_id: str | None = None,
        input_summary: str | None = None,
        output_summary: str | None = None,
        reasoning: str | None = None,
        tokens_in: int = 0,
        tokens_out: int = 0,
        cost_usd: float = 0.0,
        duration_ms: int | None = None,
        error: str | None = None,
    ) -> str:
        """Persist an AgentStep and stream a ``step.finished`` event. Returns step id."""
        async with self._uow_factory() as uow:
            seq = await uow.steps.next_seq(self.job_id)
            step = AgentStep(
                job_id=self.job_id,
                execution_id=execution_id,
                seq=seq,
                type=type.value,
                role=role,
                status=status.value,
                input_summary=truncate(input_summary),
                output_summary=truncate(output_summary),
                reasoning=truncate(reasoning),
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                cost_usd=cost_usd,
                duration_ms=duration_ms,
                error=truncate(error),
            )
            await uow.steps.add(step)
            step_id = step.id

        await self.emit(
            "step.finished",
            step_id=step_id,
            seq=seq,
            step_type=type.value,
            role=role,
            status=status.value,
            reasoning=truncate(reasoning, 1200),
            duration_ms=duration_ms,
            error=error,
        )
        return step_id

    async def step_started(self, type: AgentStepType, role: str | None = None) -> None:
        await self.emit("step.started", step_type=type.value, role=role)

    async def create_execution(
        self,
        *,
        iteration: int,
        phase: ExecutionPhase,
        sandbox_id: str | None = None,
    ) -> str:
        """Create an Execution row for a test iteration and stream the event."""
        async with self._uow_factory() as uow:
            execution = Execution(
                job_id=self.job_id,
                iteration=iteration,
                phase=phase.value,
                sandbox_id=sandbox_id,
            )
            await uow.executions.add(execution)
            execution_id = execution.id
        await self.emit(
            "execution.created", execution_id=execution_id, iteration=iteration, phase=phase.value
        )
        return execution_id

    async def finish_execution(
        self,
        *,
        execution_id: str,
        result: ExecutionResult,
        total: int,
        passed: int,
        failed: int,
        skipped: int,
        duration_ms: int | None,
    ) -> None:
        async with self._uow_factory() as uow:
            execution = await uow.executions.get(execution_id)
            if execution is None:
                return
            execution.result = result.value
            execution.tests_total = total
            execution.tests_passed = passed
            execution.tests_failed = failed
            execution.tests_skipped = skipped
            execution.duration_ms = duration_ms
        await self.emit(
            "execution.result",
            execution_id=execution_id,
            result=result.value,
            total=total,
            passed=passed,
            failed=failed,
            skipped=skipped,
            duration_ms=duration_ms,
        )

    async def record_patch(
        self,
        *,
        execution_id: str | None,
        iteration: int,
        status: PatchStatus,
        diff: str,
        files_changed: int = 0,
        additions: int = 0,
        deletions: int = 0,
        rationale: str | None = None,
        critic_verdict: str | None = None,
        critic_score: float | None = None,
    ) -> str:
        async with self._uow_factory() as uow:
            patch = Patch(
                job_id=self.job_id,
                execution_id=execution_id,
                iteration=iteration,
                status=status.value,
                diff=diff,
                files_changed=files_changed,
                additions=additions,
                deletions=deletions,
                rationale=truncate(rationale),
                critic_verdict=truncate(critic_verdict),
                critic_score=critic_score,
            )
            await uow.patches.add(patch)
            patch_id = patch.id
        event_type: JobEventType = (
            "patch.applied" if status == PatchStatus.APPLIED else "patch.proposed"
        )
        await self.emit(
            event_type,
            patch_id=patch_id,
            iteration=iteration,
            status=status.value,
            files_changed=files_changed,
            additions=additions,
            deletions=deletions,
        )
        return patch_id

    async def record_metric(
        self,
        *,
        name: str,
        value_num: float | None = None,
        value_json: Any | None = None,
        scope: MetricScope = MetricScope.JOB,
        execution_id: str | None = None,
    ) -> None:
        async with self._uow_factory() as uow:
            await uow.metrics.record(
                job_id=self.job_id,
                name=name,
                scope=scope,
                value_num=value_num,
                value_json=value_json,
                execution_id=execution_id,
            )
        await self.emit("metric", name=name, value=value_num, scope=scope.value)
