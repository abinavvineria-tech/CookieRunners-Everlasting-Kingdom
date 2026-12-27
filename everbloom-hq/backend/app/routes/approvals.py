"""Human approval system. Consequential agent actions require CEO approval."""
from fastapi import APIRouter, HTTPException
from pydantic.v1 import BaseModel

from ..database import execute, query
from ..logger import log

router = APIRouter(prefix="/api", tags=["approvals"])


class ApprovalIn(BaseModel):
    task_id: int
    requested_by: str = "agent"
    requested_to: str = "ceo"
    reason: str | None = None


class DecisionIn(BaseModel):
    decision: str  # approved | rejected
    decided_by: str = "ceo"


@router.post("/approvals")
def create_approval(a: ApprovalIn):
    rows = query("SELECT * FROM tasks WHERE id=?", (a.task_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="task not found")
    cur = execute(
        "INSERT INTO approvals (task_id, requested_by, requested_to, status, reason) "
        "VALUES (?, ?, ?, 'pending', ?)",
        (a.task_id, a.requested_by, a.requested_to, a.reason),
    )
    log(a.requested_by, "create_approval", "approval", cur.lastrowid, {"task_id": a.task_id, "requested_to": a.requested_to, "reason": a.reason})
    return {"id": cur.lastrowid, "task_id": a.task_id, "status": "pending", "requested_to": a.requested_to}


@router.get("/approvals")
def list_approvals():
    rows = query(
        "SELECT ap.*, t.title AS task_title, t.project_id "
        "FROM approvals ap JOIN tasks t ON ap.task_id=t.id ORDER BY ap.id DESC"
    )
    return [dict(r) for r in rows]


@router.post("/approvals/{approval_id}/decision")
def decision(approval_id: int, d: DecisionIn):
    if d.decision not in ("approved", "rejected"):
        raise HTTPException(status_code=400, detail="decision must be approved or rejected")
    rows = query("SELECT * FROM approvals WHERE id=?", (approval_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="approval not found")
    if rows[0]["status"] != "pending":
        raise HTTPException(status_code=400, detail="approval already decided")
    from datetime import datetime, timezone
    decided_at = datetime.now(timezone.utc).isoformat()
    execute(
        "UPDATE approvals SET status=?, decided_at=?, decided_by=? WHERE id=?",
        (d.decision, decided_at, d.decided_by, approval_id),
    )
    # Propagate to task
    ap = dict(rows[0])
    task_status = "review" if d.decision == "approved" else "blocked"
    execute("UPDATE tasks SET approval_status=?, status=?, updated_at=datetime('now') WHERE id=?", (d.decision, task_status, ap["task_id"]))
    log(d.decided_by, f"approval_{d.decision}", "approval", approval_id, {"task_id": ap["task_id"], "decision": d.decision})
    return {"id": approval_id, "status": d.decision, "task_id": ap["task_id"], "task_status": task_status}
