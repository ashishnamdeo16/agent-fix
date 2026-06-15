"""Domain enums shared by models, DTOs, and the agent workflow.

Stored as their string ``value`` in the database for portability across SQLite
and PostgreSQL.
"""

from __future__ import annotations

from enum import Enum


class JobStatus(str, Enum):
    PENDING = "PENDING"
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    EXHAUSTED = "EXHAUSTED"  # retry limit reached without resolution
    CANCELLED = "CANCELLED"

    @property
    def is_terminal(self) -> bool:
        return self in {
            JobStatus.SUCCEEDED,
            JobStatus.FAILED,
            JobStatus.EXHAUSTED,
            JobStatus.CANCELLED,
        }


class ExecutionPhase(str, Enum):
    BASELINE = "BASELINE"
    RETRY = "RETRY"


class ExecutionResult(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    ERROR = "ERROR"
    TIMEOUT = "TIMEOUT"


class AgentStepType(str, Enum):
    INTAKE = "INTAKE"
    ANALYSIS = "ANALYSIS"
    ENV_DETECT = "ENV_DETECT"
    DEPS_INSTALL = "DEPS_INSTALL"
    BASELINE_TEST = "BASELINE_TEST"
    FAILURE_EXTRACT = "FAILURE_EXTRACT"
    ROOT_CAUSE = "ROOT_CAUSE"
    FIX_PLAN = "FIX_PLAN"
    PATCH_GEN = "PATCH_GEN"
    PATCH_VALIDATE = "PATCH_VALIDATE"
    RETEST = "RETEST"
    RETRY_PLAN = "RETRY_PLAN"
    REPORT = "REPORT"


class AgentStepStatus(str, Enum):
    STARTED = "STARTED"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class AgentRole(str, Enum):
    PLANNER = "planner"
    DEBUG = "debug"
    PATCH = "patch"
    CRITIC = "critic"
    RETRY = "retry"


class PatchStatus(str, Enum):
    PROPOSED = "PROPOSED"
    REJECTED_BY_CRITIC = "REJECTED_BY_CRITIC"
    APPLIED = "APPLIED"
    REVERTED = "REVERTED"
    FAILED = "FAILED"


class Language(str, Enum):
    PYTHON = "PYTHON"
    NODE = "NODE"
    UNKNOWN = "UNKNOWN"


class MetricScope(str, Enum):
    JOB = "job"
    EXECUTION = "execution"
    STEP = "step"
