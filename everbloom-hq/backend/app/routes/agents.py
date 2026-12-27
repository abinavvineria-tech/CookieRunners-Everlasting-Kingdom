"""Agent registration, status and adapter endpoints."""
from fastapi import APIRouter, HTTPException
from pydantic.v1 import BaseModel

from ..adapters import get_adapter
from ..database import execute, query
from ..logger import log

router = APIRouter(prefix="/api", tags=["agents"])


class AgentIn(BaseModel):
    name: str
    adapter: str
    adapter_ref: str
    department_id: int | None = None
    capabilities: list[str] = []


@router.get("/agents")
def list_agents():
    rows = query(
        "SELECT a.*, d.name AS department_name "
        "FROM agents a LEFT JOIN departments d ON a.department_id=d.id ORDER BY a.id"
    )
    return [dict(r) for r in rows]


@router.get("/adapters/health")
def adapters_health():
    out = []
    for name in ("pi", "omp", "hermes"):
        try:
            adapter = get_adapter(name)
            out.append(adapter.health_cached())
        except Exception as e:
            out.append({"adapter": name, "available": False, "error": str(e)})
    return out


@router.post("/agents")
def register_agent(agent: AgentIn):
    if agent.adapter not in ("pi", "omp", "hermes"):
        raise HTTPException(status_code=400, detail="adapter must be pi, omp, or hermes")
    # Verify adapter is reachable before registering.
    try:
        adapter = get_adapter(agent.adapter)
        health = adapter.health()
        if not health.get("available"):
            raise HTTPException(status_code=400, detail=f"{agent.adapter} adapter not available")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"{agent.adapter} adapter error: {e}")
    try:
        cur = execute(
            "INSERT INTO agents (name, adapter, adapter_ref, department_id, status, capabilities) "
            "VALUES (?, ?, ?, ?, 'online', ?)",
            (agent.name, agent.adapter, agent.adapter_ref, agent.department_id, __import__("json").dumps(agent.capabilities)),
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    log("ceo", "register_agent", "agent", cur.lastrowid, {"name": agent.name, "adapter": agent.adapter, "adapter_ref": agent.adapter_ref})
    return {"id": cur.lastrowid, "name": agent.name, "adapter": agent.adapter, "adapter_ref": agent.adapter_ref, "status": "online"}


@router.get("/agents/{agent_id}/status")
def agent_status(agent_id: int):
    rows = query("SELECT * FROM agents WHERE id=?", (agent_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="agent not found")
    agent = dict(rows[0])
    try:
        adapter = get_adapter(agent["adapter"])
        live = adapter.get_status(agent["adapter_ref"])
        agent["live"] = live
    except Exception as e:
        agent["live"] = {"error": str(e)}
    return agent
