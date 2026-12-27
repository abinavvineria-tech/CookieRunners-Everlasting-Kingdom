"""Agent run endpoint: send a prompt to an agent via its adapter."""
from fastapi import APIRouter, HTTPException
from pydantic.v1 import BaseModel

from ..adapters import get_adapter
from ..database import execute, query
from ..logger import log

router = APIRouter(prefix="/api", tags=["run"])


class RunIn(BaseModel):
    prompt: str


@router.post("/agents/{agent_id}/run")
def run_agent(agent_id: int, run: RunIn):
    rows = query("SELECT * FROM agents WHERE id=?", (agent_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="agent not found")
    agent = dict(rows[0])
    try:
        adapter = get_adapter(agent["adapter"])
        result = adapter.run(agent["adapter_ref"], run.prompt)
    except Exception as e:
        log("system", "agent_run_error", "agent", agent_id, {"adapter": agent["adapter"], "error": str(e)})
        raise HTTPException(status_code=502, detail=f"adapter run failed: {e}")
    log("system", "agent_run", "agent", agent_id, {"adapter": agent["adapter"], "adapter_ref": agent["adapter_ref"], "ok": result.get("ok")})
    return {"agent_id": agent_id, "adapter": agent["adapter"], "result": result}
