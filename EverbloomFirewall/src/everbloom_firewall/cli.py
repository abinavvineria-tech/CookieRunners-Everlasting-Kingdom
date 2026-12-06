"""Command-line interface for Everbloom Firewall / CRU Guard.

Run ``cruguard --help`` for the full command list.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from typing import Any

from . import __version__
from .audit import AuditLog, verify_log
from .backup import BackupError, BackupManager
from .monitor import Monitor
from .paths import Paths
from .policy import PolicyEngine, scope_is_permissive, scope_label
from .profiles import PROFILE_CRU, PROFILE_TERMUX, load_profiles
from .rules import Rule, RuleStore, ValidationError
from .services import build_catalog
from .theme import ENGINE_NAME, MOTTO, ORGANIZATION, Theme
from .ui import UI, clear_screen

DISCLAIMER = (
    "CRU Guard is a USER-SPACE service exposure manager. It does not filter "
    "network packets and it does not provide system-wide Android firewall "
    "protection. Android's own network stack is never modified."
)


class Context:
    """Shared runtime context for the CLI."""

    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.theme = Theme(enabled=not getattr(args, "no_color", False))
        self.ui = UI(self.theme, use_tui=not getattr(args, "no_tui", False), dry_run=getattr(args, "dry_run", False))
        self.paths = Paths(getattr(args, "home", None))
        self.dry_run = bool(getattr(args, "dry_run", False))
        self.json_output = bool(getattr(args, "json", False))
        self.catalog = build_catalog()
        self.rules = RuleStore(self.paths)
        self.audit = AuditLog(self.paths)
        self.backups = BackupManager(self.paths)
        self._rules_loaded = False

    def load_rules(self) -> None:
        if not self._rules_loaded:
            self.rules.load()
            self._rules_loaded = True

    def engine(self) -> PolicyEngine:
        self.load_rules()
        return PolicyEngine(self.rules, self.catalog)

    def emit(self, payload: Any) -> None:
        """Print a payload as JSON when --json is set."""
        if self.json_output:
            print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _print_limitations(ctx: Context) -> None:
    print(ctx.theme.dim(DISCLAIMER))


def _read_state(ctx: Context) -> dict[str, Any]:
    """Read the engine state file, returning defaults when absent."""
    path = ctx.paths.state_file
    if not path.exists():
        return {"enabled": False, "profile": None, "updated_at": None}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"enabled": False, "profile": None, "updated_at": None}
    return data if isinstance(data, dict) else {"enabled": False, "profile": None, "updated_at": None}


def _write_state(ctx: Context, state: dict[str, Any]) -> None:
    state["updated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    path = ctx.paths.state_file
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def _read_config(ctx: Context) -> dict[str, Any]:
    path = ctx.paths.config_file
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_config(ctx: Context, config: dict[str, Any]) -> None:
    path = ctx.paths.config_file
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------
def cmd_enable(ctx: Context) -> int:
    """Enable CRU Guard enforcement."""
    ctx.paths.ensure_dirs()
    state = _read_state(ctx)
    already = bool(state.get("enabled"))
    if already and not ctx.dry_run:
        ctx.ui.info("CRU Guard is already enabled.")
    if not ctx.dry_run:
        state["enabled"] = True
        _write_state(ctx, state)
    engine = ctx.engine()
    decisions = engine.apply_all(dry_run=ctx.dry_run)
    ctx.audit.append(
        "enable",
        target=ENGINE_NAME,
        result="ok",
        dry_run=ctx.dry_run,
        detail={"services": [d.service for d in decisions]},
    )
    if ctx.json_output:
        ctx.emit({"enabled": True, "dry_run": ctx.dry_run, "decisions": [d.to_dict() for d in decisions]})
        return 0
    ctx.ui.ok(f"{ENGINE_NAME} enabled." if not ctx.dry_run else f"{ENGINE_NAME} would be enabled.")
    for decision in decisions:
        if decision.applied:
            ctx.ui.info(f"{decision.service}: {decision.message}")
        elif decision.message:
            ctx.ui.dim(f"{decision.service}: {decision.message}")
    _print_limitations(ctx)
    return 0


def cmd_disable(ctx: Context) -> int:
    """Disable CRU Guard enforcement without changing any service."""
    ctx.paths.ensure_dirs()
    state = _read_state(ctx)
    if not ctx.dry_run:
        state["enabled"] = False
        _write_state(ctx, state)
    ctx.audit.append("disable", target=ENGINE_NAME, result="ok", dry_run=ctx.dry_run)
    if ctx.json_output:
        ctx.emit({"enabled": False, "dry_run": ctx.dry_run})
        return 0
    ctx.ui.ok("CRU Guard disabled. Running services were left untouched.")
    _print_limitations(ctx)
    return 0


def cmd_status(ctx: Context) -> int:
    """Show the current protection status."""
    ctx.paths.ensure_dirs()
    ctx.load_rules()
    state = _read_state(ctx)
    engine = ctx.engine()
    enabled = bool(state.get("enabled"))

    service_rows = []
    for name in sorted(ctx.catalog):
        adapter = ctx.catalog[name]
        status = adapter.detect()
        decision = engine.evaluate(name)
        service_rows.append(
            {
                "service": name,
                "installed": status.installed,
                "running": status.running,
                "observed_scope": status.current_scope,
                "desired_scope": decision.scope if decision.matched_rules else "unmanaged",
                "managed": bool(decision.matched_rules),
                "ports_open": status.ports,
            }
        )

    drift = engine.drift()
    payload = {
        "engine": ENGINE_NAME,
        "version": __version__,
        "enabled": enabled,
        "profile": state.get("profile"),
        "rule_count": len(ctx.rules.rules),
        "services": service_rows,
        "drift": drift,
        "limitations": DISCLAIMER,
    }

    if ctx.json_output:
        ctx.emit(payload)
        return 0

    ctx.ui.banner()
    if enabled:
        ctx.ui.ok(f"{ENGINE_NAME} is ENABLED")
    else:
        ctx.ui.warn(f"{ENGINE_NAME} is DISABLED")
    profile = state.get("profile")
    if profile:
        ctx.ui.info(f"Active profile: {ctx.theme.gold(profile)}")
    ctx.ui.info(f"Rules loaded: {len(ctx.rules.rules)}")

    print()
    headers = ["SERVICE", "RUNNING", "OBSERVED", "DESIRED", "PORTS"]
    rows = []
    for row in service_rows:
        desired = row["desired_scope"]
        observed = row["observed_scope"]
        running = "yes" if row["running"] else "no"
        rows.append(
            [
                row["service"],
                running,
                scope_label(observed),
                scope_label(desired) if row["managed"] else ctx.theme.dim("unmanaged"),
                ",".join(str(p) for p in row["ports_open"]) or "-",
            ]
        )
    print(ctx.ui.table(headers, rows))

    if drift:
        print()
        for entry in drift:
            if entry["drift"]:
                ctx.ui.warn(
                    f"{entry['service']}: observed {entry['observed']} but policy wants {entry['desired']}"
                )
    print()
    _print_limitations(ctx)
    return 0


def cmd_allow(ctx: Context) -> int:
    """Allow a service scope."""
    return _mutate_rule(ctx, action="allow")


def cmd_deny(ctx: Context) -> int:
    """Deny a service scope."""
    return _mutate_rule(ctx, action="deny")


def _mutate_rule(ctx: Context, action: str) -> int:
    args = ctx.args
    ctx.paths.ensure_dirs()
    ctx.load_rules()
    service = args.service
    scope = args.scope
    if action == "deny" and scope not in ("localhost",):
        # A deny rule may still express the scope it locks down.
        pass
    ports = _parse_ports(args.ports)
    profile = args.profile or "manual"

    rule = Rule(
        id=ctx.rules.next_id(),
        service=service,
        action=action,
        scope=scope,
        ports=ports,
        protocol=args.protocol,
        profile=profile,
        enabled=True,
        note=args.note or "",
    )
    try:
        rule.validate()
    except ValidationError as exc:
        ctx.ui.fail(f"Invalid rule: {exc}")
        return 2

    if ctx.dry_run:
        ctx.ui.dry(f"would add rule {rule.id}: {action} {service} scope={scope} ports={ports or 'any'}")
        ctx.audit.append(
            f"{action}-rule-dry-run",
            target=service,
            result="ok",
            dry_run=True,
            detail={"scope": scope, "ports": ports, "rule_id": rule.id},
        )
        return 0

    # Back up before changing policy.
    ctx.backups.create(label=f"before-{action}-{service}")
    try:
        ctx.rules.add(rule)
        ctx.rules.save()
    except ValidationError as exc:
        ctx.ui.fail(f"Invalid rule: {exc}")
        return 2

    ctx.audit.append(
        f"{action}-rule",
        target=service,
        result="ok",
        detail={"scope": scope, "ports": ports, "rule_id": rule.id, "profile": profile},
    )
    if ctx.json_output:
        ctx.emit({"rule": rule.to_dict()})
        return 0
    ctx.ui.ok(f"Rule {rule.id} added: {ctx.theme.gold(action)} {service} ({scope_label(scope)})")
    return 0


def _parse_ports(value: str | None) -> list[int]:
    if not value:
        return []
    ports: list[int] = []
    for chunk in value.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "-" in chunk:
            low, _, high = chunk.partition("-")
            try:
                start, end = int(low), int(high)
            except ValueError as exc:
                raise ValidationError(f"invalid port range {chunk!r}") from exc
            if start > end:
                start, end = end, start
            ports.extend(range(start, end + 1))
        else:
            try:
                ports.append(int(chunk))
            except ValueError as exc:
                raise ValidationError(f"invalid port {chunk!r}") from exc
    return sorted(set(ports))


def cmd_delete(ctx: Context) -> int:
    """Delete a rule by id."""
    ctx.paths.ensure_dirs()
    ctx.load_rules()
    rule_id = ctx.args.rule_id
    rule = ctx.rules.get(rule_id)
    if rule is None:
        ctx.ui.fail(f"No rule with id {rule_id!r}")
        return 1
    if ctx.dry_run:
        ctx.ui.dry(f"would delete rule {rule_id} ({rule.action} {rule.service})")
        return 0
    ctx.backups.create(label=f"before-delete-{rule_id}")
    ctx.rules.remove(rule_id)
    ctx.rules.save()
    ctx.audit.append("delete-rule", target=rule.service, result="ok", detail={"rule_id": rule_id})
    ctx.ui.ok(f"Rule {rule_id} deleted.")
    return 0


def cmd_rules(ctx: Context) -> int:
    """List the active rules."""
    ctx.paths.ensure_dirs()
    ctx.load_rules()
    rules = ctx.rules.rules
    if ctx.json_output:
        ctx.emit({"rules": [rule.to_dict() for rule in rules]})
        return 0
    if not rules:
        ctx.ui.info("No rules configured. Managed services default to deny (localhost only).")
        return 0
    headers = ["ID", "ACTION", "SERVICE", "SCOPE", "PORTS", "PROFILE", "NOTE"]
    rows = []
    for rule in rules:
        rows.append(
            [
                rule.id,
                rule.action,
                rule.service,
                rule.scope,
                ",".join(str(p) for p in rule.ports) or "any",
                rule.profile,
                rule.note,
            ]
        )
    print(ctx.ui.table(headers, rows))
    return 0


def cmd_monitor(ctx: Context) -> int:
    """Probe managed services and report exposure."""
    ctx.paths.ensure_dirs()
    monitor = Monitor(ctx.catalog)
    services = ctx.args.services.split(",") if ctx.args.services else None
    if ctx.args.watch:
        try:
            for report in monitor.watch(services, interval=ctx.args.interval):
                _print_report(ctx, report)
                if ctx.args.iterations:
                    break
                if not ctx.dry_run:
                    ctx.audit.append(
                        "monitor",
                        target=ctx.args.services or "all",
                        result="ok",
                        detail={"exposed": report.exposed_count},
                    )
        except KeyboardInterrupt:
            print()
            ctx.ui.info("Monitor stopped.")
        return 0
    report = monitor.scan(services)
    _print_report(ctx, report)
    if not ctx.dry_run:
        ctx.audit.append(
            "monitor",
            target=ctx.args.services or "all",
            result="ok",
            detail={"exposed": report.exposed_count},
        )
    return 0


def _print_report(ctx: Context, report) -> None:
    if ctx.json_output:
        ctx.emit(report.to_dict())
        return
    print(ctx.theme.rule_line())
    print(ctx.theme.gold(f"Exposure report — {report.generated_at}"))
    print(ctx.theme.dim(f"Interfaces: {', '.join(report.interfaces) or 'none detected'}"))
    print(ctx.theme.rule_line())
    headers = ["SERVICE", "LOOPBACK", "LAN", "EXPOSED"]
    rows = []
    for finding in report.findings:
        rows.append(
            [
                finding["service"],
                ",".join(str(p) for p in finding["loopback_open"]) or "-",
                ",".join(str(p) for p in finding["lan_open"]) or "-",
                "YES" if finding["exposed"] else "no",
            ]
        )
    print(ctx.ui.table(headers, rows))
    if report.exposed_count:
        ctx.ui.warn(f"{report.exposed_count} service(s) reachable from the local network")
    else:
        ctx.ui.ok("No managed service is reachable from the local network")
    for note in report.notes:
        ctx.ui.dim(note)


def cmd_audit(ctx: Context) -> int:
    """Show the audit trail."""
    ctx.paths.ensure_dirs()
    entries = ctx.audit.read_entries(limit=ctx.args.limit)
    if ctx.args.verify:
        problems: list[str] = []
        logs = sorted(ctx.paths.logs_dir.glob("audit-*.jsonl"))
        for path in logs:
            ok, issues = verify_log(path)
            if not ok:
                problems.extend(f"{path.name}: {issue}" for issue in issues)
        if ctx.json_output:
            ctx.emit({"verified": not problems, "problems": problems})
            return 0 if not problems else 1
        if problems:
            ctx.ui.fail("Audit chain verification failed:")
            for problem in problems:
                ctx.ui.fail(f"  {problem}")
            return 1
        ctx.ui.ok("Audit chain verified — no tampering detected.")
        return 0
    if ctx.json_output:
        ctx.emit({"entries": entries})
        return 0
    if not entries:
        ctx.ui.info("No audit entries yet.")
        return 0
    headers = ["TIMESTAMP", "ACTION", "TARGET", "RESULT", "DRY-RUN"]
    rows = [
        [
            entry.get("ts", ""),
            entry.get("action", ""),
            entry.get("target", ""),
            entry.get("result", ""),
            "yes" if entry.get("dry_run") else "no",
        ]
        for entry in entries
    ]
    print(ctx.ui.table(headers, rows))
    return 0


def cmd_reset(ctx: Context) -> int:
    """Reset rules and state to the secure defaults."""
    ctx.paths.ensure_dirs()
    ctx.load_rules()
    if not ctx.args.yes:
        confirmed = ctx.ui.confirm(
            "This removes every rule and returns managed services to localhost-only. Continue?",
            default=False,
        )
        if not confirmed:
            ctx.ui.info("Reset cancelled.")
            return 1
    if ctx.dry_run:
        ctx.ui.dry("would reset rules and state")
        return 0
    ctx.backups.create(label="before-reset")
    ctx.rules.replace([])
    ctx.rules.save()
    state = _read_state(ctx)
    state["enabled"] = False
    state["profile"] = None
    _write_state(ctx, state)
    ctx.audit.append("reset", target=ENGINE_NAME, result="ok")
    ctx.ui.ok("Rules and state reset. Managed services now default to deny (localhost only).")
    return 0


def cmd_profile(ctx: Context) -> int:
    """Manage security profiles."""
    ctx.paths.ensure_dirs()
    profiles = load_profiles(ctx.paths.profiles_dir)
    action = ctx.args.profile_action

    if action == "list":
        if ctx.json_output:
            ctx.emit({"profiles": [p.to_dict() for p in profiles.values()]})
            return 0
        headers = ["NAME", "TITLE", "RULES"]
        rows = [[name, profile.title, len(profile.rules)] for name, profile in sorted(profiles.items())]
        print(ctx.ui.table(headers, rows))
        return 0

    if action == "show":
        name = ctx.args.name
        profile = profiles.get(name)
        if profile is None:
            ctx.ui.fail(f"Unknown profile {name!r}. Available: {', '.join(sorted(profiles))}")
            return 1
        if ctx.json_output:
            ctx.emit(profile.to_dict())
            return 0
        ctx.ui.info(ctx.theme.gold(profile.title))
        print(ctx.theme.dim(profile.description))
        headers = ["ID", "ACTION", "SERVICE", "SCOPE", "PORTS", "NOTE"]
        rows = [
            [
                rule.id,
                rule.action,
                rule.service,
                rule.scope,
                ",".join(str(p) for p in rule.ports) or "any",
                rule.note,
            ]
            for rule in profile.rules
        ]
        print(ctx.ui.table(headers, rows))
        return 0

    if action == "apply":
        name = ctx.args.name
        profile = profiles.get(name)
        if profile is None:
            ctx.ui.fail(f"Unknown profile {name!r}. Available: {', '.join(sorted(profiles))}")
            return 1
        ctx.load_rules()
        if ctx.dry_run:
            ctx.ui.dry(f"would apply profile {name} ({len(profile.rules)} rules)")
            for rule in profile.rules:
                ctx.ui.dim(f"  {rule.action} {rule.service} scope={rule.scope}")
            return 0
        ctx.backups.create(label=f"before-profile-{name}")
        existing = {rule.id for rule in ctx.rules.rules}
        added = []
        for rule in profile.rules:
            if rule.id in existing:
                continue
            ctx.rules.add(rule)
            added.append(rule.id)
        ctx.rules.save()
        state = _read_state(ctx)
        state["profile"] = name
        _write_state(ctx, state)
        ctx.audit.append(
            "apply-profile",
            target=name,
            result="ok",
            detail={"added": added, "count": len(added)},
        )
        engine = ctx.engine()
        decisions = engine.apply_all(dry_run=False)
        ctx.ui.ok(f"Profile {ctx.theme.gold(name)} applied ({len(added)} rules added).")
        for decision in decisions:
            if decision.applied:
                ctx.ui.info(f"{decision.service}: {decision.message}")
        _print_limitations(ctx)
        return 0

    ctx.ui.fail(f"Unknown profile action {action!r}")
    return 2


def cmd_backup(ctx: Context) -> int:
    """Create a backup."""
    ctx.paths.ensure_dirs()
    path = ctx.backups.create(label=ctx.args.label or "manual", dry_run=ctx.dry_run)
    if ctx.dry_run:
        ctx.ui.dry(f"would create backup at {path}")
        return 0
    ctx.audit.append("backup", target=str(path), result="ok")
    ctx.ui.ok(f"Backup created: {path}")
    return 0


def cmd_restore(ctx: Context) -> int:
    """Restore a backup."""
    ctx.paths.ensure_dirs()
    backups = ctx.backups.list_backups()
    if not backups:
        ctx.ui.fail("No backups found.")
        return 1
    backup_id = ctx.args.backup_id
    if not backup_id:
        if ctx.json_output:
            ctx.emit({"backups": backups})
            return 0
        headers = ["ID", "CREATED", "LABEL", "FILES"]
        rows = [[b["id"], b["created_at"], b["label"], len(b["files"])] for b in backups]
        print(ctx.ui.table(headers, rows))
        return 0
    try:
        result = ctx.backups.restore(backup_id, dry_run=ctx.dry_run)
    except BackupError as exc:
        ctx.ui.fail(str(exc))
        return 1
    ctx.audit.append("restore", target=backup_id, result="ok", dry_run=ctx.dry_run,
                     detail={"restored": result["restored"]})
    if ctx.json_output:
        ctx.emit(result)
        return 0
    if ctx.dry_run:
        ctx.ui.dry(f"would restore {backup_id}")
        return 0
    ctx.ui.ok(f"Restored {backup_id}: {', '.join(result['restored']) or 'nothing'}")
    return 0


def cmd_menu(ctx: Context) -> int:
    """Interactive Gum menu."""
    ctx.paths.ensure_dirs()
    while True:
        clear_screen()
        ctx.ui.banner()
        state = _read_state(ctx)
        enabled = "enabled" if state.get("enabled") else "disabled"
        ctx.ui.info(f"Protection: {ctx.theme.gold(enabled)}")
        choice = ctx.ui.choose(
            "CRU Guard — Everbloom Firewall",
            [
                "Status",
                "Rules",
                "Allow service",
                "Deny service",
                "Delete rule",
                "Monitor exposure",
                "Audit trail",
                "Profiles",
                "Enable",
                "Disable",
                "Backup",
                "Restore",
                "Reset to defaults",
                "Quit",
            ],
        )
        if choice is None or choice == "Quit":
            ctx.ui.info("One Run. One Dream. One Secure Kingdom.")
            return 0
        try:
            if choice == "Status":
                cmd_status(ctx)
            elif choice == "Rules":
                cmd_rules(ctx)
            elif choice == "Allow service":
                _interactive_allow(ctx)
            elif choice == "Deny service":
                _interactive_deny(ctx)
            elif choice == "Delete rule":
                _interactive_delete(ctx)
            elif choice == "Monitor exposure":
                cmd_monitor(ctx)
            elif choice == "Audit trail":
                cmd_audit(ctx)
            elif choice == "Profiles":
                _interactive_profile(ctx)
            elif choice == "Enable":
                cmd_enable(ctx)
            elif choice == "Disable":
                cmd_disable(ctx)
            elif choice == "Backup":
                ctx.backups.create(label="menu")
                ctx.ui.ok("Backup created.")
            elif choice == "Restore":
                _interactive_restore(ctx)
            elif choice == "Reset to defaults":
                cmd_reset(ctx)
        except ValidationError as exc:
            ctx.ui.fail(f"Invalid input: {exc}")
        except Exception as exc:  # noqa: BLE001 - keep the menu alive
            ctx.ui.fail(f"Unexpected error: {exc}")
        try:
            input(ctx.theme.dim("\nPress Enter to continue…"))
        except (EOFError, KeyboardInterrupt):
            # Non-interactive stdin (piped or closed) — exit the menu cleanly.
            print()
            ctx.ui.info("One Run. One Dream. One Secure Kingdom.")
            return 0


def _interactive_allow(ctx: Context) -> None:
    service = ctx.ui.choose("Which service?", sorted(ctx.catalog))
    if not service:
        return
    scope = ctx.ui.choose("Which scope?", ["localhost", "lan", "any"])
    if not scope:
        return
    ports = ctx.ui.ask("Ports (comma separated, blank = all)", "3000,2222")
    ctx.args.service = service
    ctx.args.scope = scope
    ctx.args.ports = ports
    ctx.args.protocol = "tcp"
    ctx.args.profile = "menu"
    ctx.args.note = ctx.ui.ask("Note (optional)", "") or ""
    cmd_allow(ctx)


def _interactive_deny(ctx: Context) -> None:
    service = ctx.ui.choose("Which service?", sorted(ctx.catalog))
    if not service:
        return
    scope = ctx.ui.choose("Which scope to lock down?", ["localhost"])
    if not scope:
        return
    ports = ctx.ui.ask("Ports (comma separated, blank = all)", "3000")
    ctx.args.service = service
    ctx.args.scope = scope
    ctx.args.ports = ports
    ctx.args.protocol = "tcp"
    ctx.args.profile = "menu"
    ctx.args.note = ctx.ui.ask("Note (optional)", "") or ""
    cmd_deny(ctx)


def _interactive_delete(ctx: Context) -> None:
    ctx.load_rules()
    if not ctx.rules.rules:
        ctx.ui.info("No rules to delete.")
        return
    choice = ctx.ui.choose(
        "Which rule?",
        [f"{r.id}  {r.action} {r.service} ({r.scope})" for r in ctx.rules.rules],
    )
    if not choice:
        return
    rule_id = choice.split()[0]
    ctx.args.rule_id = rule_id
    cmd_delete(ctx)


def _interactive_profile(ctx: Context) -> None:
    profiles = load_profiles(ctx.paths.profiles_dir)
    choice = ctx.ui.choose("Which profile?", sorted(profiles))
    if not choice:
        return
    ctx.args.profile_action = "apply"
    ctx.args.name = choice
    cmd_profile(ctx)


def _interactive_restore(ctx: Context) -> None:
    backups = ctx.backups.list_backups()
    if not backups:
        ctx.ui.info("No backups available.")
        return
    choice = ctx.ui.choose("Which backup?", [f"{b['id']}  {b['label']}" for b in backups])
    if not choice:
        return
    ctx.args.backup_id = choice.split()[0]
    cmd_restore(ctx)


# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cruguard",
        description=(
            f"{ENGINE_NAME} — Everbloom Firewall by {ORGANIZATION}. "
            "User-space service exposure management for native Termux on Android. "
            "Does not filter packets and does not provide system-wide Android firewall protection."
        ),
        epilog=f"{MOTTO}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"{ENGINE_NAME} {__version__}")
    parser.add_argument("--dry-run", action="store_true", help="show what would change without changing it")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON output")
    parser.add_argument("--no-color", action="store_true", help="disable ANSI colours")
    parser.add_argument("--no-tui", action="store_true", help="disable interactive Gum menus")
    parser.add_argument("--home", help="override the configuration directory")

    sub = parser.add_subparsers(dest="command")

    p_enable = sub.add_parser("enable", help="enable CRU Guard enforcement")
    p_enable.set_defaults(func=cmd_enable)

    p_disable = sub.add_parser("disable", help="disable CRU Guard enforcement")
    p_disable.set_defaults(func=cmd_disable)

    p_status = sub.add_parser("status", help="show protection status")
    p_status.set_defaults(func=cmd_status)

    p_allow = sub.add_parser("allow", help="allow a service scope")
    p_allow.add_argument("service", help="service name (gitea, sshd, devserver)")
    p_allow.add_argument("--scope", default="lan", choices=["localhost", "lan", "any"], help="bind scope")
    p_allow.add_argument("--ports", help="comma-separated ports or ranges, e.g. 3000,2222 or 8000-8010")
    p_allow.add_argument("--protocol", default="tcp", choices=["tcp", "udp"])
    p_allow.add_argument("--profile", help="profile name to tag the rule with")
    p_allow.add_argument("--note", help="short note describing the rule")
    p_allow.set_defaults(func=cmd_allow)

    p_deny = sub.add_parser("deny", help="deny a service scope")
    p_deny.add_argument("service", help="service name (gitea, sshd, devserver)")
    p_deny.add_argument("--scope", default="localhost", choices=["localhost", "lan", "any"], help="bind scope")
    p_deny.add_argument("--ports", help="comma-separated ports or ranges")
    p_deny.add_argument("--protocol", default="tcp", choices=["tcp", "udp"])
    p_deny.add_argument("--profile", help="profile name to tag the rule with")
    p_deny.add_argument("--note", help="short note describing the rule")
    p_deny.set_defaults(func=cmd_deny)

    p_delete = sub.add_parser("delete", help="delete a rule by id")
    p_delete.add_argument("rule_id", help="rule id, e.g. r-0001")
    p_delete.set_defaults(func=cmd_delete)

    p_rules = sub.add_parser("rules", help="list active rules")
    p_rules.set_defaults(func=cmd_rules)

    p_monitor = sub.add_parser("monitor", help="probe services and report exposure")
    p_monitor.add_argument("--services", help="comma-separated service names to probe")
    p_monitor.add_argument("--watch", action="store_true", help="keep monitoring until interrupted")
    p_monitor.add_argument("--interval", type=float, default=5.0, help="seconds between scans in watch mode")
    p_monitor.add_argument("--iterations", type=int, default=0, help="stop after N scans in watch mode")
    p_monitor.set_defaults(func=cmd_monitor)

    p_audit = sub.add_parser("audit", help="show the audit trail")
    p_audit.add_argument("--limit", type=int, default=50, help="maximum number of entries")
    p_audit.add_argument("--verify", action="store_true", help="verify the audit hash chain")
    p_audit.set_defaults(func=cmd_audit)

    p_reset = sub.add_parser("reset", help="reset rules and state to secure defaults")
    p_reset.add_argument("--yes", action="store_true", help="skip the confirmation prompt")
    p_reset.set_defaults(func=cmd_reset)

    p_profile = sub.add_parser("profile", help="manage security profiles")
    p_profile.add_argument("profile_action", choices=["list", "show", "apply"], help="profile action")
    p_profile.add_argument("name", nargs="?", help="profile name")
    p_profile.set_defaults(func=cmd_profile)

    p_backup = sub.add_parser("backup", help="create a timestamped backup")
    p_backup.add_argument("--label", help="label for the backup")
    p_backup.set_defaults(func=cmd_backup)

    p_restore = sub.add_parser("restore", help="restore a backup")
    p_restore.add_argument("backup_id", nargs="?", help="backup id to restore")
    p_restore.set_defaults(func=cmd_restore)

    p_menu = sub.add_parser("menu", help="open the interactive Everbloom menu")
    p_menu.set_defaults(func=cmd_menu)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        # No command: open the interactive menu.
        args.command = "menu"
        args.func = cmd_menu
    ctx = Context(args)
    try:
        return int(args.func(ctx))
    except ValidationError as exc:
        ctx.ui.fail(f"Invalid input: {exc}")
        return 2
    except KeyboardInterrupt:
        print()
        ctx.ui.info("Interrupted.")
        return 130
    except BrokenPipeError:
        return 0


if __name__ == "__main__":
    sys.exit(main())
