"""Agent heartbeat monitoring endpoints."""
from fastapi import APIRouter, HTTPException
from pydantic.v1 import BaseModel

from ..database import execute, query
from ..logger import log

router = APIRouter(prefix="/api", tags=["heartbeat"])


class HeartbeatIn(BaseModel):
    agent_id: int
    status: str = "alive"


@router.post("/heartbeat")
def record_heartbeat(hb: HeartbeatIn):
    rows = query("SELECT * FROM agents WHERE id=?", (hb.agent_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="agent not found")
    cur = execute(
        "INSERT INTO heartbeats (agent_id, status, timestamp) VALUES (?, ?, datetime('now'))",
        (hb.agent_id, hb.status),
    )
    execute("UPDATE agents SET last_heartbeat=datetime('now'), status='online', updated_at=datetime('now') WHERE id=?", (hb.agent_id,))
    log("system", "heartbeat", "agent", hb.agent_id, {"status": hb.status})
    return {"id": cur.lastrowid, "agent_id": hb.agent_id, "status": hb.status}


@router.get("/heartbeat/{agent_id}")
def agent_heartbeat(agent_id: int):
    rows = query("SELECT * FROM agents WHERE id=?", (agent_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="agent not found")
    latest = query("SELECT * FROM heartbeats WHERE agent_id=? ORDER BY id DESC LIMIT 1", (agent_id,))
    agent = dict(rows[0])
    agent["latest_heartbeat"] = dict(latest[0]) if latest else None
    return agent
