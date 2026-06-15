"""LangGraphJobRunner — the production JobRunner that drives the agent workflow.

Replaces the Phase-2 ``BootstrapJobRunner`` (one-line swap in the container).
Responsibilities:

* build the per-job LLM router, budget tracker, and budgeted role clients
* probe the repository language to select the correct sandbox image
* create a disposable sandbox and run the compiled LangGraph to completion
* map the final state to a ``JobRunResult`` (status + report + diff + PR summary)

All persistence and live streaming happen inside the graph via the ``JobReporter``.
"""

from __future__ import annotations

from app.agents.graph.build import build_graph
from app.agents.graph.nodes import GraphDeps, GraphNodes
from app.agents.graph.state import AgentState
from app.agents.llm.base import BudgetedLLMClient, BudgetTracker, LLMResponse
from app.agents.llm.router import LLMRouter
from app.agents.roles import RoleSet
from app.core.logging import get_logger
from app.sandbox.base import SandboxManager
from app.sandbox.models import SandboxHandle
from app.schemas.enums import AgentRole, JobStatus, Language, MetricScope
from app.services.runner import JobRunContext, JobRunResult

log = get_logger(__name__)


class LangGraphJobRunner:
    def __init__(self, *, sandbox: SandboxManager) -> None:
        self._sandbox = sandbox

    async def run(self, ctx: JobRunContext) -> JobRunResult:
        reporter = ctx.reporter()
        settings = ctx.settings

        # ---- per-job budget + usage accounting ----
        job_limits = await self._job_limits(ctx)
        tracker = BudgetTracker(
            max_tokens=job_limits["token_budget"],
            max_usd=job_limits["cost_budget_usd"],
        )

        async def on_usage(resp: LLMResponse) -> None:
            async with ctx.uow_factory() as uow:
                job = await uow.jobs.get(ctx.job_id)
                if job:
                    await uow.jobs.add_usage(job, tokens=resp.total_tokens, cost_usd=resp.cost_usd)
            await reporter.record_metric(
                name="llm_call",
                value_num=float(resp.total_tokens),
                value_json={"model": resp.model, "cost_usd": resp.cost_usd},
                scope=MetricScope.STEP,
            )

        router = LLMRouter(settings)
        if router.offline:
            await reporter.progress(
                "No LLM API key configured — running with the offline stub. "
                "Set an API key (e.g. GEMINI_API_KEY) to generate real fixes."
            )
        roles = self._build_roles(router, tracker, on_usage)

        # ---- choose sandbox image via a cheap language probe ----
        language = await self._probe_language(ctx)

        # ---- run the graph inside a disposable sandbox ----
        async with self._sandbox.session(sandbox_id=ctx.job_id, language=language) as handle:
            nodes = GraphNodes(
                GraphDeps(
                    sandbox=self._sandbox,
                    handle=handle,
                    roles=roles,
                    reporter=reporter,
                    budget=tracker,
                )
            )
            graph = build_graph(nodes)
            initial = AgentState(
                job_id=ctx.job_id,
                repository_id=ctx.repository_id,
                repo_url=ctx.coordinates.url,
                max_retries=job_limits["max_retries"],
            )
            recursion_limit = (job_limits["max_retries"] + 2) * 12 + 30
            final_dict = await graph.ainvoke(
                initial, config={"recursion_limit": recursion_limit}
            )
            final = AgentState.model_validate(final_dict)

        return self._to_result(final)

    # ---- helpers ----

    async def _job_limits(self, ctx: JobRunContext) -> dict:
        s = ctx.settings
        async with ctx.uow_factory() as uow:
            job = await uow.jobs.get(ctx.job_id)
            return {
                "max_retries": job.max_retries if job else s.max_retries,
                "token_budget": (
                    job.token_budget if job and job.token_budget else s.max_tokens_per_job
                ),
                "cost_budget_usd": (
                    job.cost_budget_usd if job and job.cost_budget_usd else s.max_usd_per_job
                ),
            }

    def _build_roles(
        self, router: LLMRouter, tracker: BudgetTracker, on_usage
    ) -> RoleSet:
        def budgeted(role: AgentRole) -> BudgetedLLMClient:
            return BudgetedLLMClient(router.for_role(role), tracker, on_usage=on_usage)

        return RoleSet(
            summarizer=budgeted(AgentRole.DEBUG),
            debugger=budgeted(AgentRole.DEBUG),
            planner=budgeted(AgentRole.PLANNER),
            patcher=budgeted(AgentRole.PATCH),
            critic=budgeted(AgentRole.CRITIC),
            retry=budgeted(AgentRole.RETRY),
        )

    async def _probe_language(self, ctx: JobRunContext) -> Language:
        """Clone shallowly in a throwaway sandbox to pick the right image.

        Node and Python images both have git; we probe with the Python image,
        detect the language, then the real sandbox uses the matching toolchain.
        """
        handle: SandboxHandle | None = None
        try:
            handle = await self._sandbox.create_sandbox(
                sandbox_id=f"probe-{ctx.job_id}", language=Language.PYTHON
            )
            await self._sandbox.clone_repo(handle, ctx.coordinates.url)
            env = await self._sandbox.detect_environment(handle)
            return env.language if env.language != Language.UNKNOWN else Language.PYTHON
        except Exception as exc:  # noqa: BLE001 - probe is best-effort
            log.info("probe.failed", job_id=ctx.job_id, reason=str(exc))
            return Language.PYTHON
        finally:
            if handle is not None:
                await self._sandbox.destroy_sandbox(handle)

    def _to_result(self, state: AgentState) -> JobRunResult:
        if state.resolved:
            status = JobStatus.SUCCEEDED
        elif state.aborted:
            status = JobStatus.FAILED
        else:
            status = JobStatus.EXHAUSTED
        return JobRunResult(
            status=status,
            error=state.abort_reason if state.aborted else None,
            report_md=state.report_md,
            diff=state.final_diff or None,
            pr_summary=state.pr_summary or None,
        )
