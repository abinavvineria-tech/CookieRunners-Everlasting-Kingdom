"""Rule model, validation and JSON persistence for CRU Guard.

Rules are stored in a structured JSON document (``~/.everbloom/firewall/rules.json``).
Every rule is validated before it is accepted: malformed rules never reach
disk and never reach the enforcement layer.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from .paths import FILE_MODE, Paths

SCHEMA_VERSION = 1

VALID_ACTIONS = ("allow", "deny")
VALID_SCOPES = ("localhost", "lan", "any")
VALID_PROTOCOLS = ("tcp", "udp")

# Conservative identifier rule: lowercase letters, digits, dot, dash, underscore.
SERVICE_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
NOTE_MAX_LEN = 240


class ValidationError(ValueError):
    """Raised when user input or a rule fails validation."""


@dataclass
class Rule:
    """A single managed-service policy rule."""

    id: str
    service: str
    action: str
    scope: str
    ports: list[int] = field(default_factory=list)
    protocol: str = "tcp"
    profile: str = "manual"
    enabled: bool = True
    note: str = ""
    created_at: str = ""
    updated_at: str = ""

    # -- validation ---------------------------------------------------------
    def validate(self) -> None:
        if not SERVICE_NAME_RE.match(self.service or ""):
            raise ValidationError(
                f"invalid service name {self.service!r}: use lowercase letters, digits, '.', '_' or '-' "
                "(max 64 characters)"
            )
        if self.action not in VALID_ACTIONS:
            raise ValidationError(
                f"invalid action {self.action!r}: expected one of {', '.join(VALID_ACTIONS)}"
            )
        if self.scope not in VALID_SCOPES:
            raise ValidationError(
                f"invalid scope {self.scope!r}: expected one of {', '.join(VALID_SCOPES)}"
            )
        if self.protocol not in VALID_PROTOCOLS:
            raise ValidationError(
                f"invalid protocol {self.protocol!r}: expected one of {', '.join(VALID_PROTOCOLS)}"
            )
        if not isinstance(self.ports, list):
            raise ValidationError("ports must be a list of integers")
        for port in self.ports:
            if not isinstance(port, int) or isinstance(port, bool):
                raise ValidationError(f"invalid port {port!r}: must be an integer")
            if not (1 <= port <= 65535):
                raise ValidationError(f"invalid port {port}: must be between 1 and 65535")
        if len(set(self.ports)) != len(self.ports):
            raise ValidationError("duplicate ports in rule")
        if len(self.note) > NOTE_MAX_LEN:
            raise ValidationError(f"note is too long (max {NOTE_MAX_LEN} characters)")
        if not isinstance(self.enabled, bool):
            raise ValidationError("enabled must be a boolean")

    # -- helpers ------------------------------------------------------------
    def covers_port(self, port: int) -> bool:
        return not self.ports or port in self.ports

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Rule":
        if not isinstance(data, dict):
            raise ValidationError("rule must be a JSON object")
        try:
            rule = cls(
                id=str(data.get("id", "")),
                service=str(data.get("service", "")),
                action=str(data.get("action", "")),
                scope=str(data.get("scope", "")),
                ports=list(data.get("ports") or []),
                protocol=str(data.get("protocol", "tcp")),
                profile=str(data.get("profile", "manual")),
                enabled=bool(data.get("enabled", True)),
                note=str(data.get("note", "")),
                created_at=str(data.get("created_at", "")),
                updated_at=str(data.get("updated_at", "")),
            )
        except (TypeError, ValueError) as exc:
            raise ValidationError(f"malformed rule: {exc}") from exc
        rule.validate()
        return rule


class RuleStore:
    """Loads and saves the structured rule document."""

    def __init__(self, paths: Paths):
        self.paths = paths
        self._rules: list[Rule] = []

    # -- persistence --------------------------------------------------------
    def load(self) -> list[Rule]:
        path = self.paths.rules_file
        if not path.exists():
            self._rules = []
            return []
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise ValidationError(f"cannot read rules file {path}: {exc}") from exc
        if not raw.strip():
            self._rules = []
            return []
        try:
            document = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValidationError(f"rules file {path} is not valid JSON: {exc}") from exc
        if not isinstance(document, dict):
            raise ValidationError("rules file must contain a JSON object")
        entries = document.get("rules")
        if not isinstance(entries, list):
            raise ValidationError("rules file must contain a 'rules' array")
        rules: list[Rule] = []
        for entry in entries:
            rules.append(Rule.from_dict(entry))
        self._rules = rules
        return rules

    def save(self, rules: Iterable[Rule] | None = None) -> Path:
        if rules is not None:
            self._rules = list(rules)
        document = {
            "schema_version": SCHEMA_VERSION,
            "updated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "rules": [rule.to_dict() for rule in self._rules],
        }
        path = self.paths.rules_file
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, path)
        try:
            os.chmod(path, FILE_MODE)
        except OSError:
            pass
        return path

    # -- access -------------------------------------------------------------
    @property
    def rules(self) -> list[Rule]:
        return list(self._rules)

    def next_id(self) -> str:
        highest = 0
        for rule in self._rules:
            match = re.match(r"^r-(\d+)$", rule.id)
            if match:
                highest = max(highest, int(match.group(1)))
        return f"r-{highest + 1:04d}"

    def get(self, rule_id: str) -> Rule | None:
        for rule in self._rules:
            if rule.id == rule_id:
                return rule
        return None

    def find(self, service: str, port: int | None = None, protocol: str | None = None) -> list[Rule]:
        """Return rules matching a service (and optionally port/protocol)."""
        matches = []
        for rule in self._rules:
            if rule.service != service:
                continue
            if protocol is not None and rule.protocol != protocol:
                continue
            if port is not None and not rule.covers_port(port):
                continue
            matches.append(rule)
        return matches

    def add(self, rule: Rule) -> Rule:
        rule.validate()
        if self.get(rule.id) is not None:
            raise ValidationError(f"rule id {rule.id} already exists")
        stamp = datetime.now().astimezone().isoformat(timespec="seconds")
        if not rule.created_at:
            rule.created_at = stamp
        rule.updated_at = stamp
        self._rules.append(rule)
        return rule

    def remove(self, rule_id: str) -> Rule:
        for index, rule in enumerate(self._rules):
            if rule.id == rule_id:
                removed = self._rules.pop(index)
                return removed
        raise ValidationError(f"no rule with id {rule_id!r}")

    def replace(self, rules: Iterable[Rule]) -> None:
        validated = []
        for rule in rules:
            rule.validate()
            validated.append(rule)
        self._rules = validated
