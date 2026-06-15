from __future__ import annotations

from app.sandbox.test_parsers import (
    framework_for_command,
    parse_jest,
    parse_pytest,
    parse_test_output,
)
from app.schemas.enums import ExecutionResult

PYTEST_FAIL = """\
============================= test session starts ==============================
collected 9 items

tests/test_math.py ...F..                                                 [ 66%]
tests/test_str.py ..F                                                     [100%]

=================================== FAILURES ===================================
FAILED tests/test_math.py::test_add - assert 3 == 4
FAILED tests/test_str.py::test_upper - AssertionError: 'A' != 'a'
========================= 2 failed, 7 passed in 0.34s ==========================
"""

PYTEST_PASS = """\
============================= test session starts ==============================
collected 5 items
tests/test_ok.py .....                                                    [100%]
============================== 5 passed in 0.12s ===============================
"""

JEST_FAIL = """\
 FAIL  src/sum.test.js
  ✕ adds 1 + 2 to equal 3 (5 ms)
  ✓ subtracts

Tests:       1 failed, 1 passed, 2 total
Snapshots:   0 total
Time:        1.234 s
"""


def test_parse_pytest_failures() -> None:
    s = parse_pytest(PYTEST_FAIL, "", exit_code=1, command="pytest -q")
    assert s.result == ExecutionResult.FAIL
    assert s.passed == 7
    assert s.failed == 2
    assert s.total == 9
    assert len(s.failures) == 2
    assert s.failures[0].name == "tests/test_math.py::test_add"
    assert s.failures[0].file == "tests/test_math.py"
    assert s.duration_ms == 340


def test_parse_pytest_pass() -> None:
    s = parse_pytest(PYTEST_PASS, "", exit_code=0)
    assert s.result == ExecutionResult.PASS
    assert s.passed == 5
    assert s.failed == 0
    assert s.is_passing


def test_parse_jest_failures() -> None:
    s = parse_jest(JEST_FAIL, "", exit_code=1)
    assert s.result == ExecutionResult.FAIL
    assert s.passed == 1
    assert s.failed == 1
    assert s.total == 2
    assert s.duration_ms == 1234
    assert any("adds 1 + 2" in f.name for f in s.failures)


def test_timeout_verdict() -> None:
    s = parse_test_output("pytest", stdout="", stderr="", exit_code=124, timed_out=True)
    assert s.result == ExecutionResult.TIMEOUT


def test_unknown_framework_uses_exit_code() -> None:
    ok = parse_test_output("unknown", stdout="", stderr="", exit_code=0)
    bad = parse_test_output("unknown", stdout="", stderr="", exit_code=2)
    assert ok.result == ExecutionResult.PASS
    assert bad.result == ExecutionResult.ERROR


def test_framework_for_command() -> None:
    assert framework_for_command("pytest -q") == "pytest"
    assert framework_for_command("npx jest --ci") == "jest"
    assert framework_for_command("npm test") == "jest"
    assert framework_for_command("make check") == "unknown"
