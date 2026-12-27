"""Agent session management endpoints."""
from fastapi import APIRouter, HTTPException
from pydantic.v1 import BaseModel

from ..adapters import get_adapter
from ..database import execute, query
from ..logger import log

router = APIRouter(prefix="/api", tags=["sessions"])


class SessionIn(BaseModel):
    agent_id: int


@router.get("/sessions")
def list_sessions():
    rows = query(
        "SELECT s.*, a.name AS agent_name, a.adapter "
        "FROM agent_sessions s JOIN agents a ON s.agent_id=a.id ORDER BY s.id"
    )
    return [dict(r) for r in rows]


@router.post("/sessions")
def create_session(session: SessionIn):
    rows = query("SELECT * FROM agents WHERE id=?", (session.agent_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="agent not found")
    agent = dict(rows[0])
    try:
        adapter = get_adapter(agent["adapter"])
        result = adapter.create_session(agent["adapter_ref"])
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"session creation failed: {e}")
    session_id = None
    attach = result.get("attach") or {}
    if isinstance(attach, dict):
        session_id = attach.get("session") or attach.get("ticket")
    if not session_id:
        session_id = f"{agent['adapter']}:{agent['adapter_ref']}:session"
    try:
        cur = execute(
            "INSERT INTO agent_sessions (agent_id, session_id, adapter, status) VALUES (?, ?, ?, 'active')",
            (session.agent_id, session_id, agent["adapter"]),
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    log("system", "create_session", "agent_session", cur.lastrowid, {"agent_id": session.agent_id, "adapter": agent["adapter"], "session_id": session_id})
    return {"id": cur.lastrowid, "agent_id": session.agent_id, "session_id": session_id, "adapter": agent["adapter"], "detail": result}
