"""Server profile data model with strict validation.

A profile NEVER contains a password or passphrase. It records only
*how* to authenticate (password prompt / private key file / ssh-agent);
the secret itself is collected at connect time and discarded after.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from everbloom_ssh.core.errors import ValidationError

AuthType = Literal["password", "key", "agent"]
AUTH_TYPES = ("password", "key", "agent")

_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_USERNAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def _validate_port(port: object) -> int:
    try:
        value = int(port)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"Port must be an integer, got {port!r}") from exc
    if not 1 <= value <= 65535:
        raise ValidationError(f"Port must be between 1 and 65535, got {value}")
    return value


def validate_username(username: str) -> str:
    if not username or not _USERNAME_RE.match(username):
        raise ValidationError(f"Invalid username: {username!r}")
    return username


@dataclass
class ServerProfile:
    """One saved SSH server."""

    name: str
    host: str
    username: str
    port: int = 22
    auth_type: AuthType = "key"
    key_path: str | None = None
    connect_timeout: int = 15
    keepalive: int = 30
    description: str = ""

    def __post_init__(self) -> None:
        if not self.name or not _NAME_RE.match(self.name):
            raise ValidationError(
                "Profile name must start with a letter/digit and contain "
                "only letters, digits, '.', '_' or '-' (max 64 chars)"
            )
        host = (self.host or "").strip()
        if not host or any(ch.isspace() for ch in host) or "://" in host or "/" in host:
            raise ValidationError(f"Invalid host: {self.host!r} (expected a hostname or IP, no scheme/path)")
        self.host = host
        self.username = validate_username((self.username or "").strip())
        self.port = _validate_port(self.port)
        if self.auth_type not in AUTH_TYPES:
            raise ValidationError(f"auth_type must be one of {AUTH_TYPES}, got {self.auth_type!r}")
        if self.auth_type == "key" and not self.key_path:
            raise ValidationError("auth_type='key' requires a key_path")
        if self.key_path:
            self.key_path = str(Path(self.key_path).expanduser())
        if self.connect_timeout <= 0:
            raise ValidationError("connect_timeout must be positive")
        if int(self.keepalive) < 0:
            raise ValidationError("keepalive must be >= 0")

    # -- helpers ---------------------------------------------------------
    @property
    def expanded_key_path(self) -> Path | None:
        return Path(self.key_path).expanduser() if self.key_path else None

    def target(self) -> str:
        """user@host:port display string (safe: contains no secrets)."""
        return f"{self.username}@{self.host}:{self.port}"

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "host": self.host,
            "port": self.port,
            "username": self.username,
            "auth_type": self.auth_type,
            "key_path": self.key_path,
            "connect_timeout": self.connect_timeout,
            "keepalive": self.keepalive,
            "description": self.description,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ServerProfile":
        if not isinstance(data, dict):
            raise ValidationError(f"Profile entry must be an object, got {type(data).__name__}")
        known = {
            "name", "host", "port", "username", "auth_type", "key_path",
            "connect_timeout", "keepalive", "description",
        }
        unknown = set(data) - known
        if unknown:
            # Refuse unknown fields: a stray "password" field must never
            # be silently accepted into a profile file.
            raise ValidationError(
                f"Unknown profile field(s) {sorted(unknown)} in profile "
                f"{data.get('name', '?')!r}. Everbloom SSH profiles never store secrets."
            )
        return cls(
            name=str(data.get("name", "")),
            host=str(data.get("host", "")),
            username=str(data.get("username", "")),
            port=data.get("port", 22),
            auth_type=data.get("auth_type", "key"),  # type: ignore[arg-type]
            key_path=data.get("key_path"),
            connect_timeout=int(data.get("connect_timeout", 15)),
            keepalive=int(data.get("keepalive", 30)),
            description=str(data.get("description", "")),
        )
