"""Repository intake guardrails.

The host never executes untrusted code, but we still validate and normalize the
incoming clone URL before it ever reaches the sandbox: scheme allowlist, host
allowlist, no credentials embedded, and owner/name parsing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

from app.core.errors import RepositoryRejectedError

_GIT_SUFFIX = re.compile(r"\.git$")
_SAFE_SEGMENT = re.compile(r"^[A-Za-z0-9._-]+$")


@dataclass(frozen=True)
class RepoCoordinates:
    """Normalized, validated repository identity."""

    url: str  # canonical https clone url
    host: str
    owner: str
    name: str

    @property
    def slug(self) -> str:
        return f"{self.owner}/{self.name}"


def validate_and_parse_repo_url(raw_url: str, *, allowed_hosts: list[str]) -> RepoCoordinates:
    """Validate a repository URL against intake guardrails and parse coordinates.

    Raises:
        RepositoryRejectedError: if the URL is malformed or violates a guardrail.
    """
    url = (raw_url or "").strip()
    if not url:
        raise RepositoryRejectedError("Repository URL is empty.")

    # Normalize scp-like git URLs (git@github.com:owner/repo.git) to https.
    scp = re.match(r"^git@([^:]+):(.+)$", url)
    if scp:
        url = f"https://{scp.group(1)}/{scp.group(2)}"

    parsed = urlparse(url)

    if parsed.scheme not in {"https", "http"}:
        raise RepositoryRejectedError(
            "Only https repository URLs are supported.",
            details={"scheme": parsed.scheme},
        )

    if parsed.username or parsed.password:
        raise RepositoryRejectedError("Credentials must not be embedded in the URL.")

    host = (parsed.hostname or "").lower()
    if host not in {h.lower() for h in allowed_hosts}:
        raise RepositoryRejectedError(
            "Repository host is not allowed.",
            details={"host": host, "allowed": allowed_hosts},
        )

    path = _GIT_SUFFIX.sub("", parsed.path.strip("/"))
    segments = [s for s in path.split("/") if s]
    if len(segments) < 2:
        raise RepositoryRejectedError(
            "URL must reference an owner and repository, e.g. https://github.com/owner/repo.",
            details={"path": parsed.path},
        )

    owner, name = segments[0], segments[1]
    for seg in (owner, name):
        if not _SAFE_SEGMENT.match(seg):
            raise RepositoryRejectedError(
                "Repository owner/name contains unsupported characters.",
                details={"segment": seg},
            )

    canonical = f"https://{host}/{owner}/{name}.git"
    return RepoCoordinates(url=canonical, host=host, owner=owner, name=name)
