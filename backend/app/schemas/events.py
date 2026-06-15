"""Server-sent event payloads streamed to the dashboard.

A single ``JobEvent`` envelope carries a discriminating ``type`` and a free-form
``data`` dict so the frontend can render live state, logs, steps, and patches
without bespoke endpoints per concern.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.core.utils import now_iso

JobEventType = Literal[
    "job.status",        # job status changed
    "job.progress",      # high-level progress note
    "step.started",      # agent step began
    "step.finished",     # agent step finished (success/fail/skip)
    "execution.created",  # new test iteration started
    "execution.result",  # test iteration finished with pass/fail counts
    "patch.proposed",    # candidate patch generated
    "patch.applied",     # patch applied to workspace
    "log",               # raw log line / chunk
    "metric",            # a runtime/cost metric sample
    "report",            # final report/diff/PR summary ready
    "error",             # terminal error
    "heartbeat",         # keep-alive
]


class JobEvent(BaseModel):
    type: JobEventType
    job_id: str
    data: dict[str, Any] = Field(default_factory=dict)
    ts: str = Field(default_factory=now_iso)

    def to_sse(self) -> dict[str, str]:
        """Render as a dict consumable by ``sse_starlette``'s EventSourceResponse."""
        return {"event": self.type, "data": self.model_dump_json()}
