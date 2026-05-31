from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import DBSession
from app.services.cache_service import get_redis

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
async def health(db: DBSession):
    checks = {}

    try:
        await db.execute(text("SELECT 1"))
        checks["postgres"] = "ok"
    except Exception as e:
        checks["postgres"] = f"error: {e}"

    try:
        await get_redis().ping()
        checks["redis"] = "ok"
    except Exception as e:
        checks["redis"] = f"error: {e}"

    all_ok = all(v == "ok" for v in checks.values())
    return {"status": "ok" if all_ok else "degraded", "checks": checks}
