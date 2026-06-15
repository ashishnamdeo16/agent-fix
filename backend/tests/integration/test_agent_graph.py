"""End-to-end agent workflow test with a fake sandbox + scripted LLM.

Proves the LangGraph state machine resolves a failing repo without Docker or any
API key: baseline fails, the agent analyzes/plans/patches, the critic approves,
the retest passes, and a report/diff are produced and persisted.
"""

from __future__ import annotations

import json
import os
import tempfile

import pytest

from app.agents.graph.build import build_graph
from app.agents.graph.nodes import GraphDeps, GraphNodes
from app.agents.graph.state import AgentState
from app.agents.llm.base import BudgetedLLMClient, BudgetTracker
from app.agents.llm.stub import ScriptedLLMClient
from app.agents.roles import RoleSet
from app.core.config import Settings
from app.db.base import Database
from app.db.repositories.uow import UnitOfWorkFactory
from app.models.job import Job
from app.models.repository import Repository
from app.observability.events import EventBroker
from app.observability.reporter import JobReporter
from app.sandbox.base import SandboxManager
from app.sandbox.models import (
    CommandResult,
    EnvDetection,
    PatchApplyResult,
    SandboxHandle,
    TestCaseResult,
    TestSummary,
)
from app.schemas.enums import AgentRole, ExecutionResult, Language, PatchStatus

FIX_DIFF = (
    "diff --git a/calc.py b/calc.py\n"
    "--- a/calc.py\n"
    "+++ b/calc.py\n"
    "@@ -1,2 +1,2 @@\n"
    " def add(a, b):\n"
    "-    return a - b\n"
    "+    return a + b\n"
)

SCRIPT = {
    AgentRole.DEBUG: json.dumps(
        {
            "failures": [
                {
                    "test_name": "tests/test_calc.py::test_add",
                    "file": "calc.py",
                    "message": "assert 3 == 4",
                }
            ],
            "summary": "add() subtracts instead of adds",
            "suspected_files": ["calc.py"],
            "hypothesis": "wrong operator",
            "confidence": 0.9,
        }
    ),
    AgentRole.PLANNER: json.dumps(
        {"approach": "Fix the operator in add()", "steps": ["Change - to +"],
         "target_files": ["calc.py"]}
    ),
    AgentRole.PATCH: json.dumps(
        {"diff": FIX_DIFF, "rationale": "use + operator", "target_files": ["calc.py"]}
    ),
    AgentRole.CRITIC: json.dumps(
        {"approved": True, "score": 0.95, "reasons": "minimal correct fix"}
    ),
    AgentRole.RETRY: json.dumps(
        {"should_continue": False, "strategy": "revert", "guidance": "n/a"}
    ),
}


class FakeSandbox(SandboxManager):
    def __init__(self) -> None:
        self.patched = False

    async def create_sandbox(self, *, sandbox_id: str, language: Language) -> SandboxHandle:
        return SandboxHandle(
            id=sandbox_id, container_id="fake", name="fake",
            language=language, repo_dir="/workspace/repo",
        )

    async def clone_repo(self, handle, url, *, commit=None) -> CommandResult:
        return CommandResult(command="git clone", exit_code=0)

    async def detect_environment(self, handle) -> EnvDetection:
        return EnvDetection(
            language=Language.PYTHON, package_manager="pip",
            install_command="pip install -e .", test_command="pytest -q",
            files_found=["pyproject.toml"],
        )

    async def install_dependencies(self, handle, env) -> CommandResult:
        return CommandResult(command="pip install", exit_code=0)

    async def go_offline(self, handle) -> None:
        handle.online = False

    async def run_tests(self, handle, env) -> TestSummary:
        if self.patched:
            return TestSummary(
                framework="pytest", result=ExecutionResult.PASS,
                total=2, passed=2, failed=0, raw_stdout="2 passed",
            )
        return TestSummary(
            framework="pytest", result=ExecutionResult.FAIL,
            total=2, passed=1, failed=1,
            failures=[TestCaseResult(name="tests/test_calc.py::test_add",
                                     file="calc.py", status="failed", message="assert 3 == 4")],
            raw_stdout="FAILED tests/test_calc.py::test_add - assert 3 == 4",
        )

    async def read_files(self, handle, paths, *, max_bytes=16000) -> dict[str, str]:
        return {"calc.py": "def add(a, b):\n    return a - b\n"}

    async def apply_patch(self, handle, diff) -> PatchApplyResult:
        if diff.strip():
            self.patched = True
            return PatchApplyResult(applied=True, files_changed=1, additions=1, deletions=1)
        return PatchApplyResult(applied=False, error="empty diff")

    async def get_diff(self, handle) -> str:
        return FIX_DIFF if self.patched else ""

    async def revert(self, handle) -> CommandResult:
        self.patched = False
        return CommandResult(command="git checkout", exit_code=0)

    async def collect_logs(self, handle) -> str:
        return ""

    async def destroy_sandbox(self, handle) -> None:
        return None

    async def reap_orphans(self) -> int:
        return 0


@pytest.fixture()
async def db():
    tmpdir = tempfile.mkdtemp(prefix="autofix-graph-")
    path = os.path.join(tmpdir, "g.db")
    settings = Settings(database_url=f"sqlite+aiosqlite:///{path}")
    database = Database(settings)
    await database.create_all()
    yield database
    await database.dispose()


async def _seed_job(uow_factory: UnitOfWorkFactory, max_retries: int = 3) -> tuple[str, str]:
    async with uow_factory() as uow:
        repo = Repository(url="https://github.com/acme/calc.git", host="github.com",
                          owner="acme", name="calc")
        await uow.repositories.add(repo)
        job = Job(repository_id=repo.id, status="RUNNING", max_retries=max_retries)
        await uow.jobs.add(job)
        return job.id, repo.id


def _roles(client):
    tracker = BudgetTracker(max_tokens=1_000_000, max_usd=100.0)

    def b():
        return BudgetedLLMClient(client, tracker)

    role_set = RoleSet(
        summarizer=b(), debugger=b(), planner=b(), patcher=b(), critic=b(), retry=b()
    )
    return role_set, tracker


async def test_graph_resolves_failing_repo(db) -> None:
    uow_factory = UnitOfWorkFactory(db)
    broker = EventBroker()
    job_id, repo_id = await _seed_job(uow_factory)
    reporter = JobReporter(job_id=job_id, uow_factory=uow_factory, broker=broker)

    client = ScriptedLLMClient(SCRIPT)
    roles, tracker = _roles(client)
    sandbox = FakeSandbox()
    handle = await sandbox.create_sandbox(sandbox_id=job_id, language=Language.PYTHON)

    nodes = GraphNodes(
        GraphDeps(sandbox=sandbox, handle=handle, roles=roles, reporter=reporter, budget=tracker)
    )
    graph = build_graph(nodes)

    initial = AgentState(
        job_id=job_id, repository_id=repo_id,
        repo_url="https://github.com/acme/calc.git", max_retries=3,
    )
    final_dict = await graph.ainvoke(initial, config={"recursion_limit": 100})
    final = AgentState.model_validate(final_dict)

    assert final.resolved is True
    assert "Resolved" in final.report_md
    assert "calc" in final.pr_summary
    assert final.final_diff.strip()

    # Persistence: baseline FAIL + retry PASS executions, and an APPLIED patch.
    async with uow_factory() as uow:
        executions = await uow.executions.list_for_job(job_id)
        patches = await uow.patches.list_for_job(job_id)
    results = {e.iteration: e.result for e in executions}
    assert results.get(0) == ExecutionResult.FAIL.value
    assert results.get(1) == ExecutionResult.PASS.value
    assert any(p.status == PatchStatus.APPLIED.value for p in patches)


async def test_graph_baseline_already_passing(db) -> None:
    """If the baseline is green, the agent reports success without patching."""
    uow_factory = UnitOfWorkFactory(db)
    broker = EventBroker()
    job_id, repo_id = await _seed_job(uow_factory)
    reporter = JobReporter(job_id=job_id, uow_factory=uow_factory, broker=broker)

    client = ScriptedLLMClient(SCRIPT)
    roles, tracker = _roles(client)
    sandbox = FakeSandbox()
    sandbox.patched = True  # tests pass from the start
    handle = await sandbox.create_sandbox(sandbox_id=job_id, language=Language.PYTHON)

    nodes = GraphNodes(
        GraphDeps(sandbox=sandbox, handle=handle, roles=roles, reporter=reporter, budget=tracker)
    )
    graph = build_graph(nodes)
    initial = AgentState(job_id=job_id, repository_id=repo_id,
                         repo_url="https://github.com/acme/calc.git", max_retries=3)
    final = AgentState.model_validate(await graph.ainvoke(initial, config={"recursion_limit": 100}))

    assert final.resolved is True
    assert client.calls == []  # no LLM roles were invoked
