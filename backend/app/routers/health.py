"""Health check router (OBS-04)."""

from datetime import datetime, timezone

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app import __version__
from app.config import settings
from app.dependencies import get_db, get_redis
from app.logging_config import get_logger

logger = get_logger(__name__)
router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    """Basic health check with version info."""
    return {
        "status": "ok",
        "version": __version__,
        "environment": settings.ENVIRONMENT,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/health/live")
async def health_live():
    """Liveness probe: confirms the process is running. No dependency checks."""
    return {"status": "alive"}


@router.get("/health/ready")
async def health_ready(
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """Readiness check: verify DB and Redis connectivity without leaking internals."""
    checks: dict[str, str] = {}
    all_ok = True

    try:
        await db.execute(text("SELECT 1"))
        checks["db"] = "ok"
    except Exception:
        logger.warning("readiness_check_failed", component="database")
        checks["db"] = "error"
        all_ok = False

    try:
        pong = await redis.ping()
        checks["redis"] = "ok" if pong else "error"
        if not pong:
            all_ok = False
    except Exception:
        logger.warning("readiness_check_failed", component="redis")
        checks["redis"] = "error"
        all_ok = False

    status_code = 200 if all_ok else 503
    return JSONResponse(
        content={"status": "ready" if all_ok else "degraded", **checks},
        status_code=status_code,
    )
