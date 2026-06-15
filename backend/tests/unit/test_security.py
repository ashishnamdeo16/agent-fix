from __future__ import annotations

import pytest

from app.core.errors import RepositoryRejectedError
from app.core.security import validate_and_parse_repo_url

ALLOWED = ["github.com"]


def test_parses_https_url() -> None:
    coords = validate_and_parse_repo_url(
        "https://github.com/psf/requests", allowed_hosts=ALLOWED
    )
    assert coords.owner == "psf"
    assert coords.name == "requests"
    assert coords.url == "https://github.com/psf/requests.git"
    assert coords.slug == "psf/requests"


def test_strips_dot_git_and_trailing_slash() -> None:
    coords = validate_and_parse_repo_url(
        "https://github.com/psf/requests.git/", allowed_hosts=ALLOWED
    )
    assert coords.name == "requests"


def test_normalizes_scp_style() -> None:
    coords = validate_and_parse_repo_url(
        "git@github.com:psf/requests.git", allowed_hosts=ALLOWED
    )
    assert coords.host == "github.com"
    assert coords.slug == "psf/requests"


def test_rejects_disallowed_host() -> None:
    with pytest.raises(RepositoryRejectedError):
        validate_and_parse_repo_url("https://evil.com/a/b", allowed_hosts=ALLOWED)


def test_rejects_embedded_credentials() -> None:
    with pytest.raises(RepositoryRejectedError):
        validate_and_parse_repo_url(
            "https://user:pass@github.com/a/b", allowed_hosts=ALLOWED
        )


def test_rejects_missing_repo_segment() -> None:
    with pytest.raises(RepositoryRejectedError):
        validate_and_parse_repo_url("https://github.com/onlyowner", allowed_hosts=ALLOWED)


def test_rejects_non_https_scheme() -> None:
    with pytest.raises(RepositoryRejectedError):
        validate_and_parse_repo_url("ftp://github.com/a/b", allowed_hosts=ALLOWED)
