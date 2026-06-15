"""LangGraph node implementations.

Each node is an async method on ``GraphNodes`` that reads the ``AgentState`` and
returns a partial update dict (LangGraph merges it). Side effects go through
injected dependencies: the sandbox, the role set, and the reporter (which both
persists and live-streams). LLM/budget/sandbox errors are caught and converted
into an ``aborted`` state so the graph always reaches the report node.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from app.agents.graph.state import AgentState, IterationRecord
from app.agents.llm.base import BudgetTracker
from app.agents.roles import RoleSet
from app.core.errors import BudgetExceededError
from app.core.logging import get_logger
from app.observability.reporter import JobReporter
from app.sandbox.base import SandboxManager
from app.sandbox.models import SandboxHandle, TestSummary
from app.schemas.enums import (
    AgentRole,
    AgentStepStatus,
    AgentStepType,
    ExecutionPhase,
    Language,
    PatchStatus,
)

log = get_logger(__name__)


def _tally(summary: TestSummary) -> str:
    return f"{summary.result.value}: {summary.passed} passed, {summary.failed} failed"


@dataclass
class GraphDeps:
    sandbox: SandboxManager
    handle: SandboxHandle
    roles: RoleSet
    reporter: JobReporter
    budget: BudgetTracker


class GraphNodes:
    def __init__(self, deps: GraphDeps) -> None:
        self.d = deps

    # ---- helpers ----

    def _skip(self, state: AgentState) -> bool:
        return state.aborted or state.resolved

    async def _abort(self, state: AgentState, step: AgentStepType, reason: str) -> dict:
        await self.d.reporter.record_step(
            type=step, status=AgentStepStatus.FAILED, error=reason
        )
        return {"aborted": True, "abort_reason": reason}

    def _repo_context(self, state: AgentState) -> str:
        files = ", ".join(state.present_files[:50])
        test_cmd = state.env.test_command if state.env else "?"
        return (
            f"Language: {state.language.value}\n"
            f"Test command: {test_cmd}\n"
            f"Top-level files: {files}\n"
            f"Repo summary: {state.repo_summary}"
        )

    # ---- nodes ----

    async def intake(self, state: AgentState) -> dict:
        await self.d.reporter.step_started(AgentStepType.INTAKE)
        try:
            res = await self.d.sandbox.clone_repo(
                self.d.handle, state.repo_url, commit=state.commit
            )
        except Exception as exc:  # noqa: BLE001
            return await self._abort(state, AgentStepType.INTAKE, f"clone failed: {exc}")
        await self.d.reporter.record_step(
            type=AgentStepType.INTAKE,
            status=AgentStepStatus.SUCCEEDED,
            input_summary=state.repo_url,
            output_summary=f"cloned into {self.d.handle.repo_dir}",
            duration_ms=res.duration_ms,
        )
        return {}

    async def analysis(self, state: AgentState) -> dict:
        if self._skip(state):
            return {}
        await self.d.reporter.step_started(AgentStepType.ANALYSIS)
        listing = await self.d.sandbox.read_files(self.d.handle, ["README.md"], max_bytes=1500)
        summary = (listing.get("README.md", "") or "")[:500]
        await self.d.reporter.record_step(
            type=AgentStepType.ANALYSIS,
            status=AgentStepStatus.SUCCEEDED,
            output_summary="analyzed repository structure",
            reasoning="Collected top-level layout and README context for downstream reasoning.",
        )
        return {"repo_summary": summary}

    async def env_detect(self, state: AgentState) -> dict:
        if self._skip(state):
            return {}
        await self.d.reporter.step_started(AgentStepType.ENV_DETECT)
        env = await self.d.sandbox.detect_environment(self.d.handle)
        present = sorted(set(env.files_found))
        if env.language == Language.UNKNOWN:
            return await self._abort(
                state,
                AgentStepType.ENV_DETECT,
                "Unsupported project: no Python or Node.js markers found.",
            )
        await self.d.reporter.record_step(
            type=AgentStepType.ENV_DETECT,
            status=AgentStepStatus.SUCCEEDED,
            output_summary=f"{env.language.value} / {env.package_manager}",
            reasoning=f"Detected {env.language.value} using {env.package_manager}; "
            f"test command: {env.test_command}",
        )
        return {"env": env, "language": env.language, "present_files": present}

    async def deps_install(self, state: AgentState) -> dict:
        if self._skip(state) or state.env is None:
            return {}
        await self.d.reporter.step_started(AgentStepType.DEPS_INSTALL)
        res = await self.d.sandbox.install_dependencies(self.d.handle, state.env)
        status = AgentStepStatus.SUCCEEDED if res.ok else AgentStepStatus.FAILED
        await self.d.reporter.record_step(
            type=AgentStepType.DEPS_INSTALL,
            status=status,
            output_summary=f"exit={res.exit_code} ({'ok' if res.ok else 'failed'})",
            duration_ms=res.duration_ms,
            error=None if res.ok else res.stderr[-1500:],
        )
        # Continue even if install reports non-zero; some suites still run.
        return {"install_ok": res.ok, "install_log": res.combined[-4000:]}

    async def baseline_test(self, state: AgentState) -> dict:
        if self._skip(state) or state.env is None:
            return {}
        await self.d.reporter.step_started(AgentStepType.BASELINE_TEST)
        execution_id = await self.d.reporter.create_execution(
            iteration=0, phase=ExecutionPhase.BASELINE, sandbox_id=self.d.handle.id
        )
        summary = await self.d.sandbox.run_tests(self.d.handle, state.env)
        await self._finish_exec(execution_id, summary)
        await self.d.reporter.record_step(
            type=AgentStepType.BASELINE_TEST,
            status=AgentStepStatus.SUCCEEDED,
            output_summary=_tally(summary),
        )
        updates: dict = {
            "baseline": summary,
            "last_test": summary,
            "iterations": [
                IterationRecord(
                    iteration=0, result=summary.result.value,
                    passed=summary.passed, failed=summary.failed,
                )
            ],
        }
        if summary.is_passing:
            updates["resolved"] = True
        return updates

    async def failure_extract(self, state: AgentState) -> dict:
        if self._skip(state) or state.last_test is None:
            return {}
        await self.d.reporter.step_started(AgentStepType.FAILURE_EXTRACT, role="debug")
        try:
            failures, resp = await self.d.roles.summarizer.summarize(
                test_command=state.env.test_command if state.env else "",
                logs=state.last_test.raw_stdout + "\n" + state.last_test.raw_stderr,
            )
        except BudgetExceededError as exc:
            return await self._abort(state, AgentStepType.FAILURE_EXTRACT, str(exc))
        await self._llm_step(
            AgentStepType.FAILURE_EXTRACT, AgentRole.DEBUG, resp,
            output_summary=f"{len(failures)} structured failure(s)",
            reasoning="Normalized raw test logs into structured failures.",
        )
        # Fall back to parser-derived failures if the model returned none.
        if not failures and state.last_test.failures:
            from app.agents.schemas import StructuredFailure

            failures = [
                StructuredFailure(test_name=f.name, file=f.file, message=f.message)
                for f in state.last_test.failures
            ]
        return {"failures": failures}

    async def root_cause(self, state: AgentState) -> dict:
        if self._skip(state):
            return {}
        await self.d.reporter.step_started(AgentStepType.ROOT_CAUSE, role="debug")
        try:
            rc, resp = await self.d.roles.debugger.analyze(
                failures=state.failures, repo_context=self._repo_context(state)
            )
        except BudgetExceededError as exc:
            return await self._abort(state, AgentStepType.ROOT_CAUSE, str(exc))
        await self._llm_step(
            AgentStepType.ROOT_CAUSE, AgentRole.DEBUG, resp,
            output_summary=rc.summary,
            reasoning=rc.hypothesis or rc.summary,
        )
        return {"root_cause": rc}

    async def fix_plan(self, state: AgentState) -> dict:
        if self._skip(state) or state.root_cause is None:
            return {}
        await self.d.reporter.step_started(AgentStepType.FIX_PLAN, role="planner")
        try:
            plan, resp = await self.d.roles.planner.plan(
                root_cause=state.root_cause, retry_guidance=state.retry_guidance
            )
        except BudgetExceededError as exc:
            return await self._abort(state, AgentStepType.FIX_PLAN, str(exc))
        await self._llm_step(
            AgentStepType.FIX_PLAN, AgentRole.PLANNER, resp,
            output_summary=plan.approach,
            reasoning="; ".join(plan.steps) or plan.approach,
        )
        return {"plan": plan}

    async def patch_gen(self, state: AgentState) -> dict:
        if self._skip(state) or state.plan is None:
            return {}
        await self.d.reporter.step_started(AgentStepType.PATCH_GEN, role="patch")
        target_files = state.plan.target_files or (
            state.root_cause.suspected_files if state.root_cause else []
        )
        contents = await self.d.sandbox.read_files(self.d.handle, target_files)
        file_blob = "\n\n".join(
            f"--- {path} ---\n{body}" for path, body in contents.items()
        )[:12000]
        try:
            patch, resp = await self.d.roles.patcher.generate(
                plan=state.plan, file_contents=file_blob, retry_guidance=state.retry_guidance
            )
        except BudgetExceededError as exc:
            return await self._abort(state, AgentStepType.PATCH_GEN, str(exc))
        await self._llm_step(
            AgentStepType.PATCH_GEN, AgentRole.PATCH, resp,
            output_summary=f"diff with {len(patch.diff.splitlines())} lines",
            reasoning=patch.rationale,
        )
        return {"patch": patch}

    async def patch_validate(self, state: AgentState) -> dict:
        if self._skip(state) or state.patch is None or state.plan is None:
            return {}
        await self.d.reporter.step_started(AgentStepType.PATCH_VALIDATE, role="critic")

        if not state.patch.diff.strip():
            verdict_reason = "Empty patch; nothing to apply."
            await self.d.reporter.record_step(
                type=AgentStepType.PATCH_VALIDATE, status=AgentStepStatus.FAILED,
                role="critic", output_summary="rejected: empty patch", reasoning=verdict_reason,
            )
            await self.d.reporter.record_patch(
                execution_id=None, iteration=state.retry_count + 1,
                status=PatchStatus.REJECTED_BY_CRITIC, diff=state.patch.diff,
                rationale=state.patch.rationale, critic_verdict=verdict_reason,
            )
            from app.agents.schemas import CriticVerdict

            return {"critic": CriticVerdict(approved=False, reasons=verdict_reason)}

        try:
            verdict, resp = await self.d.roles.critic.review(
                plan=state.plan, diff=state.patch.diff
            )
        except BudgetExceededError as exc:
            return await self._abort(state, AgentStepType.PATCH_VALIDATE, str(exc))

        status = AgentStepStatus.SUCCEEDED if verdict.approved else AgentStepStatus.SKIPPED
        decision = "approved" if verdict.approved else "rejected"
        await self._llm_step(
            AgentStepType.PATCH_VALIDATE, AgentRole.CRITIC, resp,
            status=status,
            output_summary=f"{decision} (score={verdict.score})",
            reasoning=verdict.reasons,
        )
        if not verdict.approved:
            await self.d.reporter.record_patch(
                execution_id=None, iteration=state.retry_count + 1,
                status=PatchStatus.REJECTED_BY_CRITIC, diff=state.patch.diff,
                rationale=state.patch.rationale, critic_verdict=verdict.reasons,
                critic_score=verdict.score,
            )
        return {"critic": verdict}

    async def retest(self, state: AgentState) -> dict:
        if self._skip(state) or state.patch is None or state.env is None:
            return {}
        iteration = state.retry_count + 1
        await self.d.reporter.step_started(AgentStepType.RETEST, role="patch")

        apply_res = await self.d.sandbox.apply_patch(self.d.handle, state.patch.diff)
        if not apply_res.applied:
            await self.d.reporter.record_step(
                type=AgentStepType.RETEST, status=AgentStepStatus.FAILED,
                output_summary="patch did not apply", error=apply_res.error,
            )
            await self.d.reporter.record_patch(
                execution_id=None, iteration=iteration, status=PatchStatus.FAILED,
                diff=state.patch.diff, files_changed=apply_res.files_changed,
                additions=apply_res.additions, deletions=apply_res.deletions,
                rationale=state.patch.rationale, critic_verdict=apply_res.error,
            )
            return {}  # routed to retry by the conditional edge

        execution_id = await self.d.reporter.create_execution(
            iteration=iteration, phase=ExecutionPhase.RETRY, sandbox_id=self.d.handle.id
        )
        await self.d.reporter.record_patch(
            execution_id=execution_id, iteration=iteration, status=PatchStatus.APPLIED,
            diff=state.patch.diff, files_changed=apply_res.files_changed,
            additions=apply_res.additions, deletions=apply_res.deletions,
            rationale=state.patch.rationale,
            critic_verdict=state.critic.reasons if state.critic else None,
            critic_score=state.critic.score if state.critic else None,
        )

        summary = await self.d.sandbox.run_tests(self.d.handle, state.env)
        await self._finish_exec(execution_id, summary)
        await self.d.reporter.record_step(
            type=AgentStepType.RETEST, status=AgentStepStatus.SUCCEEDED,
            output_summary=_tally(summary),
        )

        record = IterationRecord(
            iteration=iteration, result=summary.result.value,
            passed=summary.passed, failed=summary.failed,
        )
        updates: dict = {"last_test": summary, "iterations": [*state.iterations, record]}
        if summary.is_passing:
            updates["resolved"] = True
        else:
            # Not resolved: revert so the next attempt starts clean.
            await self.d.sandbox.revert(self.d.handle)
        return updates

    async def retry_plan(self, state: AgentState) -> dict:
        if state.aborted or state.resolved:
            return {}
        await self.d.reporter.step_started(AgentStepType.RETRY_PLAN, role="retry")
        latest = state.last_test
        logs = (latest.raw_stdout + latest.raw_stderr) if latest else ""
        history = json.dumps([r.model_dump() for r in state.iterations])
        try:
            decision, resp = await self.d.roles.retry.next_strategy(
                history=history, latest_logs=logs
            )
        except BudgetExceededError as exc:
            return await self._abort(state, AgentStepType.RETRY_PLAN, str(exc))
        new_retry_count = state.retry_count + 1
        await self._llm_step(
            AgentStepType.RETRY_PLAN, AgentRole.RETRY, resp,
            output_summary=f"strategy={decision.strategy} continue={decision.should_continue}",
            reasoning=decision.guidance,
        )
        await self.d.reporter.record_metric(name="retry_count", value_num=new_retry_count)
        return {
            "retry_count": new_retry_count,
            "retry_decision": decision,
            "retry_guidance": decision.guidance or decision.strategy,
        }

    async def report(self, state: AgentState) -> dict:
        from app.agents.report import build_report

        await self.d.reporter.step_started(AgentStepType.REPORT)
        diff = ""
        if state.resolved:
            try:
                diff = await self.d.sandbox.get_diff(self.d.handle)
            except Exception:  # noqa: BLE001
                diff = ""
        state.tokens_used = self.d.budget.tokens_used
        state.cost_usd = self.d.budget.cost_usd
        report_md, pr_summary = build_report(state, diff)
        await self.d.reporter.record_step(
            type=AgentStepType.REPORT,
            status=AgentStepStatus.SUCCEEDED,
            output_summary="resolved" if state.resolved else (state.abort_reason or "exhausted"),
        )
        return {"final_diff": diff, "report_md": report_md, "pr_summary": pr_summary}

    # ---- internal ----

    async def _finish_exec(self, execution_id: str, summary: TestSummary) -> None:
        await self.d.reporter.finish_execution(
            execution_id=execution_id,
            result=summary.result,
            total=summary.total,
            passed=summary.passed,
            failed=summary.failed,
            skipped=summary.skipped,
            duration_ms=summary.duration_ms,
        )

    async def _llm_step(
        self,
        step_type: AgentStepType,
        role: AgentRole,
        resp,  # noqa: ANN001 - LLMResponse
        *,
        status: AgentStepStatus = AgentStepStatus.SUCCEEDED,
        output_summary: str | None = None,
        reasoning: str | None = None,
    ) -> None:
        await self.d.reporter.record_step(
            type=step_type,
            status=status,
            role=role.value,
            output_summary=output_summary,
            reasoning=reasoning,
            tokens_in=resp.tokens_in,
            tokens_out=resp.tokens_out,
            cost_usd=resp.cost_usd,
        )
