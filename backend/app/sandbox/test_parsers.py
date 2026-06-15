"""Parse raw test runner output into a normalized ``TestSummary``.

Pure functions over captured stdout/stderr + exit code so they unit-test
without a sandbox. Supports pytest and jest; the verdict logic is shared.

Design: parse counts from the runner's own summary line (robust across
versions) and collect individual failures for the agent's root-cause step.
"""

from __future__ import annotations

import re

from app.sandbox.models import TestCaseResult, TestSummary
from app.schemas.enums import ExecutionResult

# ---- pytest -----------------------------------------------------------------

# Summary line, e.g.:
#   "===== 3 failed, 5 passed, 1 skipped, 2 errors in 1.23s ====="
#   "===== 10 passed in 0.42s ====="
_PYTEST_COUNT = re.compile(r"(\d+)\s+(passed|failed|skipped|errors?|xfailed|xpassed)")
_PYTEST_DURATION = re.compile(r"in\s+([\d.]+)s")
# Failing test ids, e.g. "FAILED tests/test_x.py::test_y - AssertionError: ..."
_PYTEST_FAILED = re.compile(r"^FAILED\s+(\S+?)(?:\s+-\s+(.*))?$", re.MULTILINE)
_PYTEST_ERROR = re.compile(r"^ERROR\s+(\S+?)(?:\s+-\s+(.*))?$", re.MULTILINE)


def parse_pytest(stdout: str, stderr: str, exit_code: int, *, timed_out: bool = False,
                 command: str = "") -> TestSummary:
    text = f"{stdout}\n{stderr}"
    counts = {"passed": 0, "failed": 0, "skipped": 0, "errors": 0}
    for num, kind in _PYTEST_COUNT.findall(text):
        key = "errors" if kind.startswith("error") else kind
        if key in counts:
            counts[key] += int(num)

    failures: list[TestCaseResult] = []
    for node_id, msg in _PYTEST_FAILED.findall(text):
        file = node_id.split("::", 1)[0]
        failures.append(
            TestCaseResult(name=node_id, file=file, status="failed", message=(msg or None))
        )
    for node_id, msg in _PYTEST_ERROR.findall(text):
        file = node_id.split("::", 1)[0]
        failures.append(
            TestCaseResult(name=node_id, file=file, status="error", message=(msg or None))
        )

    duration_ms = None
    dmatch = _PYTEST_DURATION.search(text)
    if dmatch:
        duration_ms = int(float(dmatch.group(1)) * 1000)

    total = counts["passed"] + counts["failed"] + counts["skipped"] + counts["errors"]
    result = _verdict(
        exit_code=exit_code,
        failed=counts["failed"],
        errors=counts["errors"],
        total=total,
        timed_out=timed_out,
    )

    return TestSummary(
        framework="pytest",
        command=command,
        result=result,
        total=total,
        passed=counts["passed"],
        failed=counts["failed"],
        skipped=counts["skipped"],
        errors=counts["errors"],
        duration_ms=duration_ms,
        timed_out=timed_out,
        exit_code=exit_code,
        failures=failures,
        raw_stdout=stdout,
        raw_stderr=stderr,
    )


# ---- jest -------------------------------------------------------------------

# "Tests:       1 failed, 2 passed, 3 total"
_JEST_LINE = re.compile(r"^Tests:\s+(.*)$", re.MULTILINE)
_JEST_COUNT = re.compile(r"(\d+)\s+(passed|failed|skipped|todo|total)")
# Failing cases marked with ✕ / × / "✕ name"
_JEST_FAIL = re.compile(r"^\s*[✕×✗]\s+(.*?)(?:\s+\(\d+\s*m?s\))?$", re.MULTILINE)
_JEST_TIME = re.compile(r"^Time:\s+([\d.]+)\s*s", re.MULTILINE)


def parse_jest(stdout: str, stderr: str, exit_code: int, *, timed_out: bool = False,
               command: str = "") -> TestSummary:
    text = f"{stdout}\n{stderr}"
    counts = {"passed": 0, "failed": 0, "skipped": 0, "total": 0}
    line = _JEST_LINE.search(text)
    if line:
        for num, kind in _JEST_COUNT.findall(line.group(1)):
            if kind in counts:
                counts[kind] = int(num)

    failures = [
        TestCaseResult(name=name.strip(), status="failed")
        for name in _JEST_FAIL.findall(text)
        if name.strip()
    ]

    duration_ms = None
    tmatch = _JEST_TIME.search(text)
    if tmatch:
        duration_ms = int(float(tmatch.group(1)) * 1000)

    total = counts["total"] or (counts["passed"] + counts["failed"] + counts["skipped"])
    result = _verdict(
        exit_code=exit_code,
        failed=counts["failed"],
        errors=0,
        total=total,
        timed_out=timed_out,
    )

    return TestSummary(
        framework="jest",
        command=command,
        result=result,
        total=total,
        passed=counts["passed"],
        failed=counts["failed"],
        skipped=counts["skipped"],
        errors=0,
        duration_ms=duration_ms,
        timed_out=timed_out,
        exit_code=exit_code,
        failures=failures,
        raw_stdout=stdout,
        raw_stderr=stderr,
    )


# ---- shared -----------------------------------------------------------------


def _verdict(
    *, exit_code: int, failed: int, errors: int, total: int, timed_out: bool
) -> ExecutionResult:
    if timed_out:
        return ExecutionResult.TIMEOUT
    if failed > 0 or errors > 0:
        return ExecutionResult.FAIL
    if exit_code == 0:
        return ExecutionResult.PASS
    # Non-zero exit without parsed failures: collection error, missing deps, etc.
    if total > 0:
        return ExecutionResult.PASS if exit_code == 0 else ExecutionResult.FAIL
    return ExecutionResult.ERROR


def parse_test_output(
    framework: str,
    *,
    stdout: str,
    stderr: str,
    exit_code: int,
    timed_out: bool = False,
    command: str = "",
) -> TestSummary:
    if framework == "pytest":
        return parse_pytest(stdout, stderr, exit_code, timed_out=timed_out, command=command)
    if framework == "jest":
        return parse_jest(stdout, stderr, exit_code, timed_out=timed_out, command=command)

    # Unknown framework: fall back to exit-code verdict only.
    result = ExecutionResult.TIMEOUT if timed_out else (
        ExecutionResult.PASS if exit_code == 0 else ExecutionResult.ERROR
    )
    return TestSummary(
        framework="unknown",
        command=command,
        result=result,
        exit_code=exit_code,
        timed_out=timed_out,
        raw_stdout=stdout,
        raw_stderr=stderr,
    )


def framework_for_command(test_command: str) -> str:
    cmd = test_command.lower()
    if "pytest" in cmd:
        return "pytest"
    if "jest" in cmd or "react-scripts test" in cmd:
        return "jest"
    if "npm test" in cmd or "yarn test" in cmd or "pnpm test" in cmd:
        return "jest"  # most JS repos use jest under the test script
    return "unknown"
