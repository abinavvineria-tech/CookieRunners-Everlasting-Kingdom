"""Central activity logger for Everbloom HQ.

Logs important operations (agent actions, approvals, task changes, adapter
calls) to the activity_logs table. Safe to call from request handlers.
"""
from .database import execute


def log(actor, action, entity_type, entity_id=None, details=None):
    import json

    if details is not None and not isinstance(details, str):
        details = json.dumps(details)
    execute(
        "INSERT INTO activity_logs (actor, action, entity_type, entity_id, details) "
        "VALUES (?, ?, ?, ?, ?)",
        (actor, action, entity_type, entity_id, details),
    )
