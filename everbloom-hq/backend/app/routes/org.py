"""Organization and department endpoints."""
from fastapi import APIRouter, HTTPException
from pydantic.v1 import BaseModel

from ..database import execute, query
from ..logger import log

router = APIRouter(prefix="/api", tags=["org"])


class OrgIn(BaseModel):
    name: str
    slug: str


class DeptIn(BaseModel):
    org_id: int
    name: str
    slug: str


@router.get("/organizations")
def list_organizations():
    rows = query("SELECT * FROM organizations ORDER BY id")
    return [dict(r) for r in rows]


@router.post("/organizations")
def create_organization(org: OrgIn):
    try:
        cur = execute(
            "INSERT INTO organizations (name, slug) VALUES (?, ?)",
            (org.name, org.slug),
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    log("ceo", "create_organization", "organization", cur.lastrowid, {"name": org.name, "slug": org.slug})
    return {"id": cur.lastrowid, "name": org.name, "slug": org.slug}


@router.get("/departments")
def list_departments(org_id: int | None = None):
    if org_id is not None:
        rows = query("SELECT * FROM departments WHERE org_id=? ORDER BY id", (org_id,))
    else:
        rows = query("SELECT * FROM departments ORDER BY id")
    return [dict(r) for r in rows]


@router.post("/departments")
def create_department(dept: DeptIn):
    try:
        cur = execute(
            "INSERT INTO departments (org_id, name, slug) VALUES (?, ?, ?)",
            (dept.org_id, dept.name, dept.slug),
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    log("ceo", "create_department", "department", cur.lastrowid, {"name": dept.name, "slug": dept.slug, "org_id": dept.org_id})
    return {"id": cur.lastrowid, "name": dept.name, "slug": dept.slug, "org_id": dept.org_id}
