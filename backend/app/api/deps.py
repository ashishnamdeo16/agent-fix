"""FastAPI dependency providers.

The ``Container`` is stored on ``app.state`` at startup; these helpers expose its
components to route handlers via ``Depends`` for clean, testable signatures.
"""

from __future__ import annotations

from fastapi import Request

from app.container import Container
from app.observability.events import EventBroker
from app.services.job_orchestrator import JobOrchestrator


def get_container(request: Request) -> Container:
    return request.app.state.container


def get_orchestrator(request: Request) -> JobOrchestrator:
    return request.app.state.container.orchestrator


def get_broker(request: Request) -> EventBroker:
    return request.app.state.container.broker
