"""Prompt templates for each agent role.

Each role gets a focused system prompt and a user-prompt builder. Every prompt
instructs the model to return strict JSON matching the role's schema, which the
role parses with a tolerant extractor (``llm.base.parse_into``).
"""

from __future__ import annotations

FAILURE_SUMMARIZER_SYSTEM = (
    "You are a senior test engineer. Convert raw test runner logs into a concise, "
    "structured list of failures. Be precise; do not invent failures that are not "
    "in the logs. Respond ONLY with JSON."
)


def failure_summarizer_prompt(test_command: str, logs: str) -> str:
    return (
        f"Test command: {test_command}\n\n"
        f"Raw test output (truncated):\n```\n{logs[:8000]}\n```\n\n"
        "Return JSON of the form:\n"
        '{"failures": [{"test_name": "...", "file": "...", "error_type": "...", '
        '"message": "...", "snippet": "..."}]}'
    )


ROOT_CAUSE_SYSTEM = (
    "You are an expert debugger. Given structured test failures and repository "
    "context, identify the most likely root cause and the files responsible. "
    "Think step by step internally but respond ONLY with JSON."
)


def root_cause_prompt(failures_json: str, repo_context: str) -> str:
    return (
        f"Repository context:\n{repo_context}\n\n"
        f"Structured failures:\n{failures_json}\n\n"
        "Return JSON of the form:\n"
        '{"summary": "...", "suspected_files": ["path", ...], '
        '"hypothesis": "...", "confidence": 0.0}'
    )


PLANNER_SYSTEM = (
    "You are a staff software engineer planning a minimal, targeted fix. Prefer "
    "the smallest change that makes the failing tests pass without breaking "
    "others. Respond ONLY with JSON."
)


def planner_prompt(root_cause_json: str, retry_guidance: str | None) -> str:
    extra = f"\nPrevious attempt guidance: {retry_guidance}\n" if retry_guidance else ""
    return (
        f"Root cause analysis:\n{root_cause_json}\n{extra}\n"
        "Return JSON of the form:\n"
        '{"approach": "...", "steps": ["..."], "target_files": ["path", ...]}'
    )


PATCH_SYSTEM = (
    "You are an expert software engineer. Produce a fix as a single VALID unified "
    "diff (git format) that applies cleanly from the repository root. Use correct "
    "a/ and b/ paths and accurate @@ hunk headers. Make the minimal change needed. "
    "Respond ONLY with JSON; put the diff in the 'diff' field as a string."
)


def patch_prompt(plan_json: str, file_contents: str, retry_guidance: str | None) -> str:
    extra = f"\nIncorporate this feedback: {retry_guidance}\n" if retry_guidance else ""
    return (
        f"Fix plan:\n{plan_json}\n\n"
        f"Relevant file contents:\n{file_contents}\n{extra}\n"
        "Return JSON of the form:\n"
        '{"diff": "diff --git a/... b/...\\n...", "rationale": "...", '
        '"target_files": ["path", ...]}'
    )


CRITIC_SYSTEM = (
    "You are a meticulous code reviewer. Decide whether the candidate patch is "
    "safe and likely to fix the failing tests without regressions. Reject diffs "
    "that are malformed, off-target, or risky. Respond ONLY with JSON."
)


def critic_prompt(plan_json: str, diff: str) -> str:
    return (
        f"Intended plan:\n{plan_json}\n\n"
        f"Candidate diff:\n```\n{diff[:8000]}\n```\n\n"
        "Return JSON of the form:\n"
        '{"approved": true, "score": 0.0, "reasons": "...", "concerns": ["..."]}'
    )


RETRY_SYSTEM = (
    "You are a debugging strategist. Given the history of attempts and the latest "
    "test results, decide whether to continue and which strategy to use next. "
    "Respond ONLY with JSON."
)


def retry_prompt(history: str, latest_logs: str) -> str:
    return (
        f"Attempt history:\n{history}\n\n"
        f"Latest test output (truncated):\n```\n{latest_logs[:4000]}\n```\n\n"
        "Strategies: refine | broaden_context | change_approach | revert.\n"
        "Return JSON of the form:\n"
        '{"should_continue": true, "strategy": "refine", "guidance": "..."}'
    )
