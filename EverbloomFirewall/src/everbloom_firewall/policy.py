"""Policy evaluation — the decision layer of CRU Guard.

Policy rules are evaluated per service. The evaluation order is:

1. Explicit ``deny`` rules for the service win over ``allow`` rules.
2. Among ``allow`` rules, the most permissive matching scope wins.
3. When a service is *managed* but has no matching rule at all, the default
   is **deny** (localhost only) — explicitly managed services stay closed
   until they are approved.
4. Services that are not managed at all are left untouched; CRU Guard never
   changes a service the operator has not opted in.

The engine produces *decisions*; it never performs side effects by itself.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .rules import Rule, RuleStore
from .services import SCOPE_ORDER, ServiceAdapter, scope_rank

DEFAULT_SCOPE = "localhost"


@dataclass
class Decision:
    """The policy outcome for a single service."""

    service: str
    scope: str
    reason: str
    managed: bool = False
    matched_rules: list[str] = field(default_factory=list)
    dry_run: bool = False
    applied: bool = False
    message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "service": self.service,
            "scope": self.scope,
            "reason": self.reason,
            "managed": self.managed,
            "matched_rules": self.matched_rules,
            "dry_run": self.dry_run,
            "applied": self.applied,
            "message": self.message,
        }


class PolicyEngine:
    """Evaluates rules against services and produces decisions."""

    def __init__(self, rules: RuleStore, catalog: dict[str, ServiceAdapter]):
        self.rules = rules
        self.catalog = catalog

    # -- evaluation ---------------------------------------------------------
    def managed_services(self) -> list[str]:
        """Services that have at least one rule and are known to the catalog."""
        names = {rule.service for rule in self.rules.rules}
        return sorted(name for name in names if name in self.catalog)

    def evaluate(self, service: str) -> Decision:
        """Return the decision for a single service."""
        if service not in self.catalog:
            raise KeyError(f"unknown service {service!r}")

        matches = self.rules.find(service)
        matched_ids = [rule.id for rule in matches]

        denies = [rule for rule in matches if rule.action == "deny"]
        allows = [rule for rule in matches if rule.action == "allow"]

        if denies:
            scope = min((rule.scope for rule in denies), key=scope_rank)
            reason = f"deny rule(s) {', '.join(r.id for r in denies)} matched"
            return Decision(
                service=service,
                scope=scope,
                reason=reason,
                managed=True,
                matched_rules=matched_ids,
            )

        if allows:
            scope = max((rule.scope for rule in allows), key=scope_rank)
            reason = f"allow rule(s) {', '.join(r.id for r in allows)} matched"
            return Decision(
                service=service,
                scope=scope,
                reason=reason,
                managed=True,
                matched_rules=matched_ids,
            )

        # Default-deny for explicitly managed services until approved.
        return Decision(
            service=service,
            scope=DEFAULT_SCOPE,
            reason="no matching rule — default deny (localhost only)",
            managed=False,
            matched_rules=[],
        )

    def evaluate_all(self) -> list[Decision]:
        decisions = []
        for service in sorted(self.catalog):
            decisions.append(self.evaluate(service))
        return decisions

    def effective_scope(self, service: str) -> str:
        return self.evaluate(service).scope

    # -- application --------------------------------------------------------
    def apply(self, service: str, dry_run: bool = False) -> Decision:
        """Apply the evaluated policy to a service's configuration.

        Only services that already have an explicit rule are touched.
        """
        decision = self.evaluate(service)
        decision.dry_run = dry_run
        if not decision.matched_rules:
            decision.message = "not managed by an explicit rule — left untouched"
            return decision

        adapter = self.catalog[service]
        changed, message = adapter.apply_scope(decision.scope, dry_run=dry_run)
        decision.applied = changed
        decision.message = message
        return decision

    def apply_all(self, dry_run: bool = False) -> list[Decision]:
        return [self.apply(service, dry_run=dry_run) for service in self.managed_services()]

    # -- drift --------------------------------------------------------------
    def drift(self) -> list[dict[str, Any]]:
        """Compare desired policy with observed service state."""
        report: list[dict[str, Any]] = []
        for service in self.managed_services():
            decision = self.evaluate(service)
            adapter = self.catalog[service]
            observed = adapter.current_scope()
            entry = {
                "service": service,
                "desired": decision.scope,
                "observed": observed,
                "drift": observed not in ("unknown", decision.scope),
                "reason": decision.reason,
            }
            report.append(entry)
        return report


def scope_label(scope: str) -> str:
    """Human-readable description of a bind scope."""
    return {
        "localhost": "localhost only (127.0.0.1)",
        "lan": "LAN reachable",
        "any": "all interfaces (0.0.0.0)",
        "unknown": "unknown",
    }.get(scope, scope)


def scope_is_permissive(scope: str) -> bool:
    return scope in ("lan", "any")


__all__ = [
    "Decision",
    "PolicyEngine",
    "DEFAULT_SCOPE",
    "SCOPE_ORDER",
    "scope_label",
    "scope_is_permissive",
    "Rule",
]
