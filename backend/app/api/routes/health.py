from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_container
from app.container import Container

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(container: Container = Depends(get_container)) -> dict:
    db_ok = False
    try:
        db_ok = await container.db.healthcheck()
    except Exception:  # noqa: BLE001
        db_ok = False
    s = container.settings
    return {
        "status": "ok" if db_ok else "degraded",
        "env": s.app_env,
        "db": db_ok,
        "queue_depth": await container.queue.depth(),
        "default_model": f"{s.llm_default_provider}:{s.llm_default_model}",
    }
