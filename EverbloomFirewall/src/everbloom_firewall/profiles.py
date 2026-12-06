"""Configuration and security profiles for CRU Guard.

Two profiles ship with the tool:

``cru``
    The Cookie Runners United security profile. Keeps collaboration
    services reachable on the LAN while leaving development surfaces local.

``termux``
    The native Termux security profile. Everything is bound to localhost —
    the strictest posture for a personal device.

Profiles are plain JSON documents so they can be reviewed, diffed and edited
before they are applied.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from .rules import Rule, ValidationError

PROFILE_CRU = "cru"
PROFILE_TERMUX = "termux"
PROFILE_DEV_LOCAL = "dev-local"


@dataclass
class Profile:
    """A named collection of rules that can be applied as a unit."""

    name: str
    title: str
    description: str
    organization: str = "Cookie Runners United"
    rules: list[Rule] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "organization": self.organization,
            "rules": [rule.to_dict() for rule in self.rules],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Profile":
        if not isinstance(data, dict):
            raise ValidationError("profile must be a JSON object")
        name = str(data.get("name", "")).strip()
        if not name:
            raise ValidationError("profile is missing a name")
        rules = [Rule.from_dict(entry) for entry in (data.get("rules") or [])]
        return cls(
            name=name,
            title=str(data.get("title", name)),
            description=str(data.get("description", "")),
            organization=str(data.get("organization", "Cookie Runners United")),
            rules=rules,
        )


def _rule(
    rule_id: str,
    service: str,
    action: str,
    scope: str,
    ports: list[int],
    profile: str,
    note: str,
) -> Rule:
    return Rule(
        id=rule_id,
        service=service,
        action=action,
        scope=scope,
        ports=ports,
        protocol="tcp",
        profile=profile,
        enabled=True,
        note=note,
    )


def default_profiles() -> dict[str, Profile]:
    """Return the built-in profiles."""
    cru = Profile(
        name=PROFILE_CRU,
        title="Cookie Runners United — collaborative kingdom",
        description=(
            "Gitea and SSH stay reachable on the local network so the squad can "
            "work together, while development servers remain bound to localhost. "
            "One Run. One Dream. One Secure Kingdom."
        ),
        organization="Cookie Runners United",
        rules=[
            _rule("p-cru-001", "gitea", "allow", "lan", [3000], PROFILE_CRU,
                  "Gitea web reachable on the LAN for squad collaboration"),
            _rule("p-cru-002", "gitea", "allow", "lan", [2222], PROFILE_CRU,
                  "Gitea built-in SSH reachable on the LAN"),
            _rule("p-cru-003", "sshd", "allow", "lan", [8022], PROFILE_CRU,
                  "Termux SSH reachable on the LAN for remote administration"),
            _rule("p-cru-004", "devserver", "deny", "localhost", [3000, 5000, 5173, 8000, 8080], PROFILE_CRU,
                  "Development servers stay local to the device"),
        ],
    )

    termux = Profile(
        name=PROFILE_TERMUX,
        title="Native Termux — device-local lockdown",
        description=(
            "Every managed service is bound to localhost. Nothing is reachable "
            "from the local network. Use this profile on a personal device or "
            "when travelling on untrusted Wi-Fi."
        ),
        organization="Cookie Runners United",
        rules=[
            _rule("p-tmx-001", "gitea", "deny", "localhost", [3000], PROFILE_TERMUX,
                  "Gitea web bound to localhost only"),
            _rule("p-tmx-002", "gitea", "deny", "localhost", [2222], PROFILE_TERMUX,
                  "Gitea built-in SSH bound to localhost only"),
            _rule("p-tmx-003", "sshd", "deny", "localhost", [8022], PROFILE_TERMUX,
                  "Termux SSH bound to localhost only"),
            _rule("p-tmx-004", "devserver", "deny", "localhost", [3000, 5000, 5173, 8000, 8080], PROFILE_TERMUX,
                  "Development servers bound to localhost only"),
        ],
    )

    dev_local = Profile(
        name=PROFILE_DEV_LOCAL,
        title="Local development — loopback only",
        description=(
            "Development servers run on loopback so they can be previewed in a "
            "browser without exposing them to the local network."
        ),
        organization="Cookie Runners United",
        rules=[
            _rule("p-dev-001", "devserver", "deny", "localhost", [3000, 5000, 5173, 8000, 8080], PROFILE_DEV_LOCAL,
                  "Development servers restricted to localhost"),
        ],
    )

    return {PROFILE_CRU: cru, PROFILE_TERMUX: termux, PROFILE_DEV_LOCAL: dev_local}


def load_profiles(directory) -> dict[str, Profile]:
    """Load built-in profiles plus any JSON profiles in ``directory``."""
    profiles = default_profiles()
    try:
        paths = sorted(directory.glob("*.json"))
    except (AttributeError, OSError):
        return profiles
    for path in paths:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        try:
            profile = Profile.from_dict(data)
        except ValidationError:
            continue
        profiles[profile.name] = profile
    return profiles


def profile_to_json(profile: Profile) -> str:
    return json.dumps(profile.to_dict(), indent=2, ensure_ascii=False) + "\n"
