from __future__ import annotations

import time

from starlette.testclient import TestClient


def test_health(test_app) -> None:
    with TestClient(test_app) as client:
        resp = client.get("/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] in {"ok", "degraded"}
        assert "default_model" in body


def test_create_and_reach_terminal(test_app) -> None:
    """Job is accepted, the repository is recorded, and it reaches a terminal state.

    The LangGraph runner needs Docker to actually fix code; in CI without a Docker
    daemon the job terminates as FAILED (sandbox unavailable). Either way the
    lifecycle, persistence, and API contract are exercised end to end.
    """
    with TestClient(test_app) as client:
        resp = client.post("/jobs", json={"repo_url": "https://github.com/psf/requests"})
        assert resp.status_code == 202
        job_id = resp.json()["id"]

        terminal = {"SUCCEEDED", "FAILED", "EXHAUSTED", "CANCELLED"}
        status = None
        for _ in range(100):
            detail = client.get(f"/jobs/{job_id}").json()
            status = detail["status"]
            if status in terminal:
                break
            time.sleep(0.1)

        assert status in terminal
        detail = client.get(f"/jobs/{job_id}").json()
        assert detail["repository"]["owner"] == "psf"


def test_rejects_bad_url(test_app) -> None:
    with TestClient(test_app) as client:
        resp = client.post("/jobs", json={"repo_url": "https://evil.com/a/b"})
        assert resp.status_code == 400
        assert resp.json()["error"]["code"] == "repository_rejected"


def test_job_not_found(test_app) -> None:
    with TestClient(test_app) as client:
        resp = client.get("/jobs/does-not-exist")
        assert resp.status_code == 404
