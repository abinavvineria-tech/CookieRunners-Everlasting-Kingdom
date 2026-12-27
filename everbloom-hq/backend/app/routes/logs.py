"""Activity log endpoints."""
from fastapi import APIRouter

from ..database import query

router = APIRouter(prefix="/api", tags=["logs"])


@router.get("/logs")
def list_logs(limit: int = 100):
    rows = query("SELECT * FROM activity_logs ORDER BY id DESC LIMIT ?", (limit,))
    return [dict(r) for r in rows]
