"""Connection history (JSON-lines, mode 0600).

History records *that* a connection was attempted/succeeded/failed,
when, to which profile — and a sanitised diagnostic message. It never
records passwords, passphrases, key material or terminal content.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from everbloom_ssh.logging.redact import redact
from everbloom_ssh.profiles.models import ServerProfile


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


@dataclass
class HistoryEntry:
    profile: str
    host: str
    port: int
    username: str
    status: str  # success | failure | disconnect
    timestamp: str = field(default_factory=_now_iso)
    duration_s: float | None = None
    message: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "HistoryEntry":
        return cls(
            profile=str(data.get("profile", "")),
            host=str(data.get("host", "")),
            port=int(data.get("port", 22)),
            username=str(data.get("username", "")),
            status=str(data.get("status", "")),
            timestamp=str(data.get("timestamp", "")),
            duration_s=data.get("duration_s"),
            message=str(data.get("message", "")),
        )


def entry_for_profile(profile: ServerProfile, status: str, message: str = "",
                      duration_s: float | None = None,
                      secrets: tuple[str, ...] = ()) -> HistoryEntry:
    return HistoryEntry(
        profile=profile.name,
        host=profile.host,
        port=profile.port,
        username=profile.username,
        status=status,
        duration_s=round(duration_s, 3) if duration_s is not None else None,
        message=redact(message, secrets)[:500],
    )


class HistoryStore:
    """Append-only connection history in a JSON-lines file."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def _ensure(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if not self.path.exists():
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT, 0o600)
            os.close(fd)

    def append(self, entry: HistoryEntry) -> None:
        self._ensure()
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry.to_dict()) + "\n")

    def read(self, limit: int = 50, profile: str | None = None) -> list[HistoryEntry]:
        """Latest entries first; optionally filtered by profile name."""
        if not self.path.exists():
            return []
        entries: list[HistoryEntry] = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                entry = HistoryEntry.from_dict(json.loads(line))
            except (json.JSONDecodeError, TypeError, ValueError):
                continue  # tolerate a torn last line after a crash
            if profile is None or entry.profile == profile:
                entries.append(entry)
        entries.reverse()
        return entries[:limit] if limit > 0 else entries

    def clear(self) -> int:
        """Delete all history; returns the number of entries removed."""
        count = len(self.read(limit=0))
        self._ensure()
        self.path.write_text("", encoding="utf-8")
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass
        return count
