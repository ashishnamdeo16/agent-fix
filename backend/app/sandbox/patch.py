"""Patch utilities: diff statistics and shell-safe application commands.

``diff_stats`` is pure (uses ``unidiff``) and unit-testable. The command
builders return argv/strings the DockerSandbox executes inside the container via
``git apply`` — we prefer git's 3-way apply so partial/fuzzy patches are handled
gracefully and conflicts are surfaced as a non-zero exit.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass

from unidiff import PatchSet
from unidiff.errors import UnidiffParseError


@dataclass
class DiffStats:
    files_changed: int
    additions: int
    deletions: int
    valid: bool
    error: str | None = None


def diff_stats(diff_text: str) -> DiffStats:
    """Compute (files, +lines, -lines) from a unified diff string."""
    if not diff_text or not diff_text.strip():
        return DiffStats(0, 0, 0, valid=False, error="empty diff")
    try:
        patch = PatchSet(diff_text)
    except (UnidiffParseError, Exception) as exc:  # noqa: BLE001
        return DiffStats(0, 0, 0, valid=False, error=f"unparsable diff: {exc}")

    if len(patch) == 0:
        return DiffStats(0, 0, 0, valid=False, error="no file changes found in diff")

    additions = sum(f.added for f in patch)
    deletions = sum(f.removed for f in patch)
    return DiffStats(
        files_changed=len(patch),
        additions=additions,
        deletions=deletions,
        valid=True,
    )


def build_apply_script(diff_text: str, *, repo_dir: str) -> str:
    """Return a shell script that writes the diff and applies it with git.

    The diff is base64-encoded so arbitrary content (quotes, newlines, unicode)
    survives the shell round-trip safely. We try a strict apply first, then a
    3-way apply as a fallback.
    """
    encoded = base64.b64encode(diff_text.encode("utf-8")).decode("ascii")
    return (
        f"cd {repo_dir} && "
        f"printf '%s' '{encoded}' | base64 -d > /tmp/autofix.patch && "
        "( git apply --whitespace=nowarn /tmp/autofix.patch "
        "|| git apply --3way --whitespace=nowarn /tmp/autofix.patch )"
    )


def build_diff_command(repo_dir: str) -> str:
    """Command that emits the current working-tree diff (the agent's output)."""
    return f"cd {repo_dir} && git add -A -N . && git diff"


def build_revert_script(repo_dir: str) -> str:
    """Discard all working-tree changes (used by the Retry Planner to reset)."""
    return f"cd {repo_dir} && git checkout -- . && git clean -fd"
