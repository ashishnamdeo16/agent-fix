"""FastAPI application entrypoint.

Creates the composition root, wires routes, registers error handlers, and binds
startup/shutdown to the container lifecycle. Run locally with:

    uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import executions, health, jobs, repositories
from app.container import Container
from app.core.config import get_settings
from app.core.errors import register_exception_handlers


@asynccontextmanager
async def lifespan(app: FastAPI):
    container = Container()
    app.state.container = container
    await container.startup()
    try:
        yield
    finally:
        await container.shutdown()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="AutoFix Agent API",
        version="0.1.0",
        description="Autonomous software-engineering agent: clone, detect, fix, retest, report.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if settings.app_env == "local" else [],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    app.include_router(health.router)
    app.include_router(jobs.router)
    app.include_router(repositories.router)
    app.include_router(executions.router)
    return app


app = create_app()
