"""Tamper-evident, timestamped audit logging for CRU Guard.

Every mutating action is appended to a daily JSONL log under
``~/.everbloom/firewall/logs/audit-YYYY-MM-DD.jsonl``.

Security guarantees
-------------------
* Secrets are never written: values under sensitive keys are redacted, and
  long opaque blobs are masked.
* Each entry carries ``prev`` / ``hash`` fields forming a SHA-256 chain, so
  tampering with an earlier line is detectable via :func:`verify_log`.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from .paths import FILE_MODE, Paths

REDACTED = "***REDACTED***"

_SENSITIVE_KEY = re.compile(
    r"(pass(word|wd)?|secret|token|api[_-]?key|private[_-]?key|"
    r"authorization|credential|cookie|session|private)",
    re.IGNORECASE,
)
_OPAQUE_BLOB = re.compile(r"^[A-Za-z0-9+/=_-]{40,}$")

# Fields are always allowed through even if they match the sensitive regex,
# because they carry no secret material.
_ALLOWED_KEYS = {
    "actor",
    "action",
    "target",
    "result",
    "detail",
    "dry_run",
    "ts",
    "prev",
    "hash",
    "service",
    "scope",
    "rule_id",
    "profile",
    "mode",
    "count",
    "version",
}


def _redact_value(value: Any) -> Any:
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if isinstance(key, str) and key.lower() not in _ALLOWED_KEYS and _SENSITIVE_KEY.search(key):
                out[key] = REDACTED
            else:
                out[key] = _redact_value(item)
        return out
    if isinstance(value, list):
        return [_redact_value(item) for item in value]
    if isinstance(value, str) and _OPAQUE_BLOB.match(value):
        return REDACTED
    return value


def compute_hash(entry: dict[str, Any]) -> str:
    """Return the chain hash for an entry (excluding its own ``hash`` field)."""
    payload = {k: v for k, v in entry.items() if k != "hash"}
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


class AuditLog:
    """Append-only audit trail stored as daily JSONL files."""

    def __init__(self, paths: Paths):
        self.paths = paths

    # -- writing ------------------------------------------------------------
    def append(
        self,
        action: str,
        *,
        target: str = "",
        result: str = "ok",
        detail: dict[str, Any] | None = None,
        actor: str | None = None,
        dry_run: bool = False,
        timestamp: datetime | None = None,
    ) -> dict[str, Any]:
        """Append one audit entry and return it."""
        stamp = timestamp or datetime.now().astimezone()
        path = self.paths.audit_log_for(stamp)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(path.parent, 0o700)
        except OSError:
            pass

        prev = self._last_hash(path)
        entry: dict[str, Any] = {
            "ts": stamp.isoformat(timespec="seconds"),
            "actor": actor or os.environ.get("USER") or os.environ.get("LOGNAME") or "unknown",
            "action": action,
            "target": target,
            "result": result,
            "dry_run": bool(dry_run),
            "detail": _redact_value(detail or {}),
            "prev": prev,
        }
        entry["hash"] = compute_hash(entry)

        line = json.dumps(entry, ensure_ascii=False, sort_keys=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
        try:
            os.chmod(path, FILE_MODE)
        except OSError:
            pass
        return entry

    @staticmethod
    def _last_hash(path: Path) -> str:
        if not path.exists():
            return "GENESIS"
        last = ""
        try:
            with path.open("r", encoding="utf-8") as handle:
                for line in handle:
                    if line.strip():
                        last = line
        except OSError:
            return "GENESIS"
        if not last:
            return "GENESIS"
        try:
            return json.loads(last).get("hash", "GENESIS")
        except json.JSONDecodeError:
            return "GENESIS"

    # -- reading ------------------------------------------------------------
    def read_entries(self, limit: int | None = None, files: Iterable[Path] | None = None) -> list[dict[str, Any]]:
        """Return audit entries, newest first."""
        if files is None:
            files = sorted(self.paths.logs_dir.glob("audit-*.jsonl"))
        entries: list[dict[str, Any]] = []
        for path in files:
            try:
                with path.open("r", encoding="utf-8") as handle:
                    for line in handle:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            entries.append(json.loads(line))
                        except json.JSONDecodeError:
                            entries.append({"action": "corrupt-line", "raw": line[:200], "result": "error"})
            except OSError:
                continue
        entries.reverse()
        if limit is not None and limit >= 0:
            entries = entries[:limit]
        return entries


def verify_log(path: Path) -> tuple[bool, list[str]]:
    """Verify the hash chain of a single audit log file.

    Returns ``(ok, problems)``.
    """
    problems: list[str] = []
    prev = "GENESIS"
    try:
        with path.open("r", encoding="utf-8") as handle:
            for number, line in enumerate(handle, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    problems.append(f"line {number}: invalid JSON")
                    continue
                if entry.get("prev") != prev:
                    problems.append(f"line {number}: chain break (prev mismatch)")
                expected = compute_hash(entry)
                if entry.get("hash") != expected:
                    problems.append(f"line {number}: hash mismatch")
                prev = entry.get("hash", prev)
    except OSError as exc:
        return False, [f"cannot read {path}: {exc}"]
    return (not problems), problems
