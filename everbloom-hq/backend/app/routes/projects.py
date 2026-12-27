"""Project management endpoints."""
from fastapi import APIRouter, HTTPException
from pydantic.v1 import BaseModel

from ..database import execute, query
from ..logger import log

router = APIRouter(prefix="/api", tags=["projects"])


class ProjectIn(BaseModel):
    org_id: int
    name: str
    slug: str
    description: str | None = None


@router.get("/projects")
def list_projects(org_id: int | None = None):
    if org_id is not None:
        rows = query("SELECT * FROM projects WHERE org_id=? ORDER BY id", (org_id,))
    else:
        rows = query("SELECT * FROM projects ORDER BY id")
    return [dict(r) for r in rows]


@router.post("/projects")
def create_project(project: ProjectIn):
    try:
        cur = execute(
            "INSERT INTO projects (org_id, name, slug, description) VALUES (?, ?, ?, ?)",
            (project.org_id, project.name, project.slug, project.description),
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    log("ceo", "create_project", "project", cur.lastrowid, {"name": project.name, "slug": project.slug, "org_id": project.org_id})
    return {"id": cur.lastrowid, "name": project.name, "slug": project.slug, "org_id": project.org_id}
