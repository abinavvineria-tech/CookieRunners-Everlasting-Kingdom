"""Model and API usage tracking endpoints."""
from fastapi import APIRouter, HTTPException
from pydantic.v1 import BaseModel

from ..database import execute, query
from ..logger import log

router = APIRouter(prefix="/api", tags=["usage"])


class UsageIn(BaseModel):
    agent_id: int | None = None
    adapter: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost: float = 0.0


@router.get("/usage")
def list_usage(agent_id: int | None = None):
    if agent_id is not None:
        rows = query("SELECT * FROM model_usage WHERE agent_id=? ORDER BY id DESC", (agent_id,))
    else:
        rows = query("SELECT * FROM model_usage ORDER BY id DESC")
    return [dict(r) for r in rows]


@router.post("/usage")
def record_usage(u: UsageIn):
    cur = execute(
        "INSERT INTO model_usage (agent_id, adapter, model, input_tokens, output_tokens, cost) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (u.agent_id, u.adapter, u.model, u.input_tokens, u.output_tokens, u.cost),
    )
    log("system", "record_usage", "model_usage", cur.lastrowid, {"agent_id": u.agent_id, "adapter": u.adapter, "model": u.model})
    return {"id": cur.lastrowid}
