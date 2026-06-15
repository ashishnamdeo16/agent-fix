"""Value objects exchanged with the sandbox layer.

Pydantic models so they serialize cleanly into agent state, the DB, and SSE
events. Nothing here imports Docker, so the agent and tests can depend on these
types without a daemon.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.enums import ExecutionResult, Language


class SandboxConfig(BaseModel):
    """Resolved runtime limits + container paths for one sandbox."""

    image: str
    language: Language
    cpu_limit: float = 1.0
    memory_limit: str = "2g"
    pids_limit: int = 256
    setup_timeout_seconds: int = 600
    test_timeout_seconds: int = 300
    offline_for_tests: bool = True  # disconnect network before running tests

    # Container-internal paths.
    work_dir: str = "/workspace"
    repo_dir: str = "/workspace/repo"


class SandboxHandle(BaseModel):
    """Identity of a live sandbox container."""

    id: str  # our logical id (== job_id by default)
    container_id: str
    name: str
    language: Language
    repo_dir: str
    online: bool = True


class CommandResult(BaseModel):
    """Result of a single command executed inside the sandbox."""

    command: str
    exit_code: int
    stdout: str = ""
    stderr: str = ""
    duration_ms: int = 0
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out

    @property
    def combined(self) -> str:
        if self.stderr:
            return f"{self.stdout}\n{self.stderr}".strip()
        return self.stdout.strip()


class TestCaseResult(BaseModel):
    name: str
    file: str | None = None
    status: str  # "passed" | "failed" | "skipped" | "error"
    message: str | None = None
    traceback: str | None = None


class TestSummary(BaseModel):
    """Normalized test results across frameworks."""

    framework: str  # "pytest" | "jest" | "unknown"
    command: str = ""
    result: ExecutionResult
    total: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    errors: int = 0
    duration_ms: int | None = None
    timed_out: bool = False
    exit_code: int | None = None
    failures: list[TestCaseResult] = Field(default_factory=list)
    raw_stdout: str = ""
    raw_stderr: str = ""

    @property
    def is_passing(self) -> bool:
        return self.result == ExecutionResult.PASS


class EnvDetection(BaseModel):
    """Detected project environment and the commands to set it up / test it."""

    language: Language
    package_manager: str  # pip | poetry | npm | yarn | pnpm | unknown
    install_command: str
    test_command: str
    files_found: list[str] = Field(default_factory=list)
    notes: str | None = None


class PatchApplyResult(BaseModel):
    applied: bool
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0
    error: str | None = None
    command_result: CommandResult | None = None
