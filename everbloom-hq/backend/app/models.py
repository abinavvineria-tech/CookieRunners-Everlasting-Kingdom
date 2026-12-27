"""Seed data and model helpers for Everbloom HQ.

Read-only seed: creates the default Everbloom organization, departments, and
agent registrations (Pi Coding Agent, Oh My Pi, Hermes Agent) if they do not
already exist. Never overwrites existing rows.
"""
from .database import execute, query

ORG_NAME = "Everbloom HQ"
ORG_SLUG = "everbloom-hq"

DEPARTMENTS = [
    ("Development & Architecture", "dev-architecture"),
    ("Operations & Agent Management", "operations"),
    ("Coding Workflows", "coding-workflows"),
    ("Monitoring & Approvals", "monitoring"),
]

# One registration per AI workforce agent, keyed by (adapter, adapter_ref)
AGENT_SEEDS = [
    {
        "name": "Pi Coding Agent",
        "adapter": "pi",
        "adapter_ref": "pi:coding-agent",
        "department_slug": "dev-architecture",
        "capabilities": ["development", "architecture", "code-review", "rpc"],
    },
    {
        "name": "Oh My Pi",
        "adapter": "omp",
        "adapter_ref": "omp:workflow-agent",
        "department_slug": "coding-workflows",
        "capabilities": ["coding-workflows", "sessions", "rpc"],
    },
    {
        "name": "Hermes Agent",
        "adapter": "hermes",
        "adapter_ref": "hermes:everbloom-profile",
        "department_slug": "operations",
        "capabilities": ["operations", "agent-management", "gateway", "heartbeat"],
    },
]


def _now():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


def _get_or_create_org():
    rows = query("SELECT id FROM organizations WHERE slug=?", (ORG_SLUG,))
    if rows:
        return rows[0]["id"]
    cur = execute(
        "INSERT INTO organizations (name, slug) VALUES (?, ?)",
        (ORG_NAME, ORG_SLUG),
    )
    return cur.lastrowid


def _get_or_create_department(org_id, name, slug):
    rows = query("SELECT id FROM departments WHERE org_id=? AND slug=?", (org_id, slug))
    if rows:
        return rows[0]["id"]
    cur = execute(
        "INSERT INTO departments (org_id, name, slug) VALUES (?, ?, ?)",
        (org_id, name, slug),
    )
    return cur.lastrowid


def seed():
    """Seed default org/departments/agents. Idempotent: skips existing rows."""
    org_id = _get_or_create_org()
    dept_ids = {}
    for name, slug in DEPARTMENTS:
        dept_ids[slug] = _get_or_create_department(org_id, name, slug)

    for seed_agent in AGENT_SEEDS:
        existing = query(
            "SELECT id FROM agents WHERE adapter=? AND adapter_ref=?",
            (seed_agent["adapter"], seed_agent["adapter_ref"]),
        )
        if existing:
            continue
        dept_id = dept_ids.get(seed_agent["department_slug"])
        import json
        execute(
            "INSERT INTO agents (name, adapter, adapter_ref, department_id, status, capabilities) "
            "VALUES (?, ?, ?, ?, 'pending', ?)",
            (
                seed_agent["name"],
                seed_agent["adapter"],
                seed_agent["adapter_ref"],
                dept_id,
                json.dumps(seed_agent["capabilities"]),
            ),
        )
