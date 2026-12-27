"""Project and task management endpoints."""
from fastapi import APIRouter, HTTPException
from pydantic.v1 import BaseModel

from ..database import execute, query
from ..logger import log

router = APIRouter(prefix="/api", tags=["tasks"])


class TaskIn(BaseModel):
    project_id: int
    title: str
    description: str | None = None
    priority: str = "medium"
    assignee_agent_id: int | None = None
    due_at: str | None = None


class TaskUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    status: str | None = None
    priority: str | None = None
    assignee_agent_id: int | None = None
    due_at: str | None = None


class AssignIn(BaseModel):
    agent_id: int


@router.get("/tasks")
def list_tasks(project_id: int | None = None):
    if project_id is not None:
        rows = query("SELECT * FROM tasks WHERE project_id=? ORDER BY id", (project_id,))
    else:
        rows = query("SELECT * FROM tasks ORDER BY id")
    return [dict(r) for r in rows]


@router.post("/tasks")
def create_task(task: TaskIn):
    cur = execute(
        "INSERT INTO tasks (project_id, title, description, priority, assignee_agent_id, due_at, approval_status) "
        "VALUES (?, ?, ?, ?, ?, ?, 'pending')",
        (task.project_id, task.title, task.description, task.priority, task.assignee_agent_id, task.due_at),
    )
    log("ceo", "create_task", "task", cur.lastrowid, {"title": task.title, "project_id": task.project_id, "assignee_agent_id": task.assignee_agent_id})
    return {"id": cur.lastrowid, "title": task.title, "status": "open", "approval_status": "pending"}


@router.get("/tasks/{task_id}")
def get_task(task_id: int):
    rows = query("SELECT * FROM tasks WHERE id=?", (task_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="task not found")
    return dict(rows[0])


@router.patch("/tasks/{task_id}")
def update_task(task_id: int, update: TaskUpdate):
    rows = query("SELECT * FROM tasks WHERE id=?", (task_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="task not found")
    fields = []
    params = []
    for key in ("title", "description", "status", "priority", "assignee_agent_id", "due_at"):
        val = getattr(update, key)
        if val is not None:
            fields.append(f"{key}=?")
            params.append(val)
    if not fields:
        return dict(rows[0])
    params.append(task_id)
    execute(f"UPDATE tasks SET {', '.join(fields)}, updated_at=datetime('now') WHERE id=?", tuple(params))
    log("ceo", "update_task", "task", task_id, {k: getattr(update, k) for k in ("title", "status", "priority", "assignee_agent_id") if getattr(update, k) is not None})
    return {"id": task_id, "updated": True}


@router.post("/tasks/{task_id}/assign")
def assign_task(task_id: int, assign: AssignIn):
    rows = query("SELECT * FROM tasks WHERE id=?", (task_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="task not found")
    # verify agent exists
    agents = query("SELECT * FROM agents WHERE id=?", (assign.agent_id,))
    if not agents:
        raise HTTPException(status_code=404, detail="agent not found")
    execute(
        "INSERT OR IGNORE INTO task_assignments (task_id, agent_id) VALUES (?, ?)",
        (task_id, assign.agent_id),
    )
    execute("UPDATE tasks SET assignee_agent_id=?, status='in_progress', updated_at=datetime('now') WHERE id=?", (assign.agent_id, task_id))
    log("ceo", "assign_task", "task", task_id, {"agent_id": assign.agent_id})
    return {"id": task_id, "assignee_agent_id": assign.agent_id, "status": "in_progress"}
