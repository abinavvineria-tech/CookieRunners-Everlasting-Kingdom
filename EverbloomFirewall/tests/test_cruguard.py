"""Test suite for Everbloom Firewall / CRU Guard.

Run with:  python3 -m unittest discover -s tests -v
or simply: bash tests/run_tests.sh

The suite never touches the real ~/.everbloom/firewall directory — every
test uses an isolated temporary home.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from everbloom_firewall.audit import AuditLog, compute_hash, verify_log  # noqa: E402
from everbloom_firewall.backup import BackupError, BackupManager  # noqa: E402
from everbloom_firewall.monitor import Monitor, local_interfaces, probe_port  # noqa: E402
from everbloom_firewall.paths import Paths  # noqa: E402
from everbloom_firewall.policy import PolicyEngine  # noqa: E402
from everbloom_firewall.profiles import default_profiles  # noqa: E402
from everbloom_firewall.rules import Rule, RuleStore, ValidationError  # noqa: E402
from everbloom_firewall.services import build_catalog  # noqa: E402
from everbloom_firewall.theme import Theme  # noqa: E402


class TempHomeTestCase(unittest.TestCase):
    """Base class providing an isolated configuration directory."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="cruguard-test-"))
        self.paths = Paths(self.tmp)
        self.paths.ensure_dirs()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)


class TestPaths(TempHomeTestCase):
    def test_default_home_is_everbloom_firewall(self) -> None:
        from everbloom_firewall.paths import default_home

        # The override must not leak in from the ambient environment.
        previous = os.environ.pop("EVERBLOOM_FIREWALL_HOME", None)
        try:
            self.assertTrue(str(default_home()).endswith(".everbloom/firewall"))
        finally:
            if previous is not None:
                os.environ["EVERBLOOM_FIREWALL_HOME"] = previous

    def test_env_override(self) -> None:
        from everbloom_firewall.paths import default_home

        os.environ["EVERBLOOM_FIREWALL_HOME"] = str(self.tmp)
        try:
            self.assertEqual(default_home(), self.tmp)
        finally:
            del os.environ["EVERBLOOM_FIREWALL_HOME"]

    def test_ensure_dirs_creates_structure(self) -> None:
        self.assertTrue(self.paths.logs_dir.is_dir())
        self.assertTrue(self.paths.backups_dir.is_dir())
        self.assertTrue(self.paths.rules_file.parent.is_dir())

    def test_audit_log_path_is_timestamped(self) -> None:
        from datetime import datetime

        stamp = datetime(2026, 12, 6, 10, 30)
        self.assertEqual(self.paths.audit_log_for(stamp).name, "audit-2026-12-06.jsonl")


class TestRuleValidation(TempHomeTestCase):
    def test_valid_rule(self) -> None:
        rule = Rule(id="r-0001", service="gitea", action="allow", scope="lan", ports=[3000])
        rule.validate()  # must not raise

    def test_rejects_bad_service_name(self) -> None:
        for bad in ["Gitea!", "gitea; rm -rf /", "../etc", "gitea web", ""]:
            with self.subTest(bad=bad):
                rule = Rule(id="r-1", service=bad, action="allow", scope="lan")
                with self.assertRaises(ValidationError):
                    rule.validate()

    def test_rejects_bad_action(self) -> None:
        rule = Rule(id="r-1", service="gitea", action="drop", scope="lan")
        with self.assertRaises(ValidationError):
            rule.validate()

    def test_rejects_bad_scope(self) -> None:
        rule = Rule(id="r-1", service="gitea", action="allow", scope="everything")
        with self.assertRaises(ValidationError):
            rule.validate()

    def test_rejects_out_of_range_port(self) -> None:
        for bad in [0, -1, 65536, 99999]:
            with self.subTest(port=bad):
                rule = Rule(id="r-1", service="gitea", action="allow", scope="lan", ports=[bad])
                with self.assertRaises(ValidationError):
                    rule.validate()

    def test_rejects_non_integer_port(self) -> None:
        rule = Rule(id="r-1", service="gitea", action="allow", scope="lan", ports=["3000"])
        with self.assertRaises(ValidationError):
            rule.validate()

    def test_rejects_duplicate_ports(self) -> None:
        rule = Rule(id="r-1", service="gitea", action="allow", scope="lan", ports=[3000, 3000])
        with self.assertRaises(ValidationError):
            rule.validate()

    def test_rejects_oversized_note(self) -> None:
        rule = Rule(id="r-1", service="gitea", action="allow", scope="lan", note="x" * 500)
        with self.assertRaises(ValidationError):
            rule.validate()


class TestRuleStore(TempHomeTestCase):
    def test_save_and_load_roundtrip(self) -> None:
        store = RuleStore(self.paths)
        store.add(Rule(id="r-0001", service="gitea", action="allow", scope="lan", ports=[3000]))
        store.save()
        reloaded = RuleStore(self.paths)
        rules = reloaded.load()
        self.assertEqual(len(rules), 1)
        self.assertEqual(rules[0].service, "gitea")
        self.assertEqual(rules[0].ports, [3000])

    def test_next_id_increments(self) -> None:
        store = RuleStore(self.paths)
        self.assertEqual(store.next_id(), "r-0001")
        store.add(Rule(id="r-0001", service="gitea", action="allow", scope="lan"))
        self.assertEqual(store.next_id(), "r-0002")

    def test_duplicate_id_rejected(self) -> None:
        store = RuleStore(self.paths)
        store.add(Rule(id="r-0001", service="gitea", action="allow", scope="lan"))
        with self.assertRaises(ValidationError):
            store.add(Rule(id="r-0001", service="sshd", action="allow", scope="lan"))

    def test_remove_unknown_rule_raises(self) -> None:
        store = RuleStore(self.paths)
        with self.assertRaises(ValidationError):
            store.remove("r-9999")

    def test_corrupt_json_rejected(self) -> None:
        self.paths.rules_file.write_text("{not valid json", encoding="utf-8")
        store = RuleStore(self.paths)
        with self.assertRaises(ValidationError):
            store.load()

    def test_invalid_stored_rule_rejected_on_load(self) -> None:
        document = {"schema_version": 1, "rules": [{"id": "r-1", "service": "BAD NAME", "action": "allow", "scope": "lan"}]}
        self.paths.rules_file.write_text(json.dumps(document), encoding="utf-8")
        store = RuleStore(self.paths)
        with self.assertRaises(ValidationError):
            store.load()

    def test_rules_file_is_private(self) -> None:
        store = RuleStore(self.paths)
        store.add(Rule(id="r-0001", service="gitea", action="allow", scope="lan"))
        store.save()
        mode = self.paths.rules_file.stat().st_mode & 0o777
        self.assertEqual(mode, 0o600, f"rules.json should be 0600, got {oct(mode)}")


class TestPolicyEngine(TempHomeTestCase):
    def _engine(self) -> PolicyEngine:
        catalog = build_catalog()
        store = RuleStore(self.paths)
        store.load()
        return PolicyEngine(store, catalog)

    def test_default_is_deny_for_managed_services(self) -> None:
        store = RuleStore(self.paths)
        store.add(Rule(id="r-0001", service="gitea", action="deny", scope="localhost"))
        engine = PolicyEngine(store, build_catalog())
        decision = engine.evaluate("gitea")
        self.assertEqual(decision.scope, "localhost")
        self.assertTrue(decision.managed)

    def test_unmanaged_service_is_not_touched(self) -> None:
        engine = self._engine()
        decision = engine.evaluate("gitea")
        self.assertEqual(decision.scope, "localhost")
        self.assertFalse(decision.managed)
        self.assertEqual(decision.matched_rules, [])

    def test_deny_beats_allow(self) -> None:
        store = RuleStore(self.paths)
        store.add(Rule(id="r-0001", service="gitea", action="allow", scope="any"))
        store.add(Rule(id="r-0002", service="gitea", action="deny", scope="localhost"))
        engine = PolicyEngine(store, build_catalog())
        self.assertEqual(engine.evaluate("gitea").scope, "localhost")

    def test_most_permissive_allow_wins(self) -> None:
        store = RuleStore(self.paths)
        store.add(Rule(id="r-0001", service="gitea", action="allow", scope="localhost"))
        store.add(Rule(id="r-0002", service="gitea", action="allow", scope="lan"))
        engine = PolicyEngine(store, build_catalog())
        self.assertEqual(engine.evaluate("gitea").scope, "lan")

    def test_unknown_service_raises(self) -> None:
        engine = self._engine()
        with self.assertRaises(KeyError):
            engine.evaluate("does-not-exist")

    def test_managed_services_listing(self) -> None:
        store = RuleStore(self.paths)
        store.add(Rule(id="r-0001", service="gitea", action="allow", scope="lan"))
        store.add(Rule(id="r-0002", service="unknown-svc", action="allow", scope="lan"))
        engine = PolicyEngine(store, build_catalog())
        self.assertEqual(engine.managed_services(), ["gitea"])


class TestProfiles(TempHomeTestCase):
    def test_builtin_profiles_exist(self) -> None:
        profiles = default_profiles()
        for name in ("cru", "termux", "dev-local"):
            self.assertIn(name, profiles)

    def test_cru_profile_keeps_gitea_on_lan(self) -> None:
        profile = default_profiles()["cru"]
        gitea_rules = [r for r in profile.rules if r.service == "gitea"]
        self.assertTrue(gitea_rules)
        self.assertTrue(all(r.action == "allow" and r.scope == "lan" for r in gitea_rules))

    def test_termux_profile_denies_everything_to_localhost(self) -> None:
        profile = default_profiles()["termux"]
        for rule in profile.rules:
            self.assertEqual(rule.scope, "localhost")
            self.assertEqual(rule.action, "deny")

    def test_profile_rules_are_valid(self) -> None:
        for profile in default_profiles().values():
            for rule in profile.rules:
                rule.validate()

    def test_dev_profile_is_localhost_only(self) -> None:
        profile = default_profiles()["dev-local"]
        for rule in profile.rules:
            self.assertEqual(rule.scope, "localhost")


class TestAuditLog(TempHomeTestCase):
    def test_append_and_read(self) -> None:
        audit = AuditLog(self.paths)
        audit.append("allow-rule", target="gitea", detail={"scope": "lan"})
        entries = audit.read_entries()
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["action"], "allow-rule")

    def test_secrets_are_redacted(self) -> None:
        audit = AuditLog(self.paths)
        entry = audit.append(
            "test",
            target="gitea",
            detail={"password": "hunter2", "token": "abc123", "api_key": "xyz", "scope": "lan"},
        )
        detail = entry["detail"]
        self.assertEqual(detail["password"], "***REDACTED***")
        self.assertEqual(detail["token"], "***REDACTED***")
        self.assertEqual(detail["api_key"], "***REDACTED***")
        self.assertEqual(detail["scope"], "lan")

    def test_long_opaque_values_redacted(self) -> None:
        audit = AuditLog(self.paths)
        blob = "A" * 64
        entry = audit.append("test", target="gitea", detail={"note": blob})
        self.assertEqual(entry["detail"]["note"], "***REDACTED***")

    def test_chain_verifies(self) -> None:
        audit = AuditLog(self.paths)
        for index in range(5):
            audit.append("action", target=f"t{index}")
        logs = list(self.paths.logs_dir.glob("audit-*.jsonl"))
        self.assertEqual(len(logs), 1)
        ok, problems = verify_log(logs[0])
        self.assertTrue(ok, f"chain should verify: {problems}")

    def test_tampering_is_detected(self) -> None:
        audit = AuditLog(self.paths)
        audit.append("action", target="t1")
        audit.append("action", target="t2")
        log = list(self.paths.logs_dir.glob("audit-*.jsonl"))[0]
        lines = log.read_text(encoding="utf-8").splitlines()
        entry = json.loads(lines[0])
        entry["target"] = "tampered"
        lines[0] = json.dumps(entry)
        log.write_text("\n".join(lines) + "\n", encoding="utf-8")
        ok, problems = verify_log(log)
        self.assertFalse(ok)
        self.assertTrue(problems)

    def test_log_file_is_private(self) -> None:
        audit = AuditLog(self.paths)
        audit.append("action", target="t")
        log = list(self.paths.logs_dir.glob("audit-*.jsonl"))[0]
        mode = log.stat().st_mode & 0o777
        self.assertEqual(mode, 0o600)

    def test_entries_newest_first(self) -> None:
        audit = AuditLog(self.paths)
        audit.append("first", target="a")
        audit.append("second", target="b")
        entries = audit.read_entries()
        self.assertEqual(entries[0]["action"], "second")


class TestBackup(TempHomeTestCase):
    def test_create_backup(self) -> None:
        store = RuleStore(self.paths)
        store.add(Rule(id="r-0001", service="gitea", action="allow", scope="lan"))
        store.save()
        manager = BackupManager(self.paths)
        path = manager.create(label="test")
        self.assertTrue(path.is_dir())
        self.assertTrue((path / "rules.json").exists())
        self.assertTrue((path / "manifest.json").exists())

    def test_list_backups(self) -> None:
        manager = BackupManager(self.paths)
        manager.create(label="one")
        manager.create(label="two")
        backups = manager.list_backups()
        self.assertEqual(len(backups), 2)
        # Backups created in the same second must still get distinct ids.
        self.assertNotEqual(backups[0]["id"], backups[1]["id"])

    def test_backups_created_in_same_second_do_not_collide(self) -> None:
        manager = BackupManager(self.paths)
        first = manager.create(label="a")
        second = manager.create(label="b")
        self.assertNotEqual(first, second)
        self.assertTrue(first.is_dir())
        self.assertTrue(second.is_dir())

    def test_restore_reverts_rules(self) -> None:
        store = RuleStore(self.paths)
        store.add(Rule(id="r-0001", service="gitea", action="allow", scope="lan"))
        store.save()
        manager = BackupManager(self.paths)
        backup = manager.create(label="before")
        # Change the rules after the backup.
        store.remove("r-0001")
        store.save()
        manager.restore(backup.name)
        reloaded = RuleStore(self.paths)
        self.assertEqual(len(reloaded.load()), 1)

    def test_restore_rejects_path_traversal(self) -> None:
        manager = BackupManager(self.paths)
        for bad in ["../../etc", "not-a-backup", "backup-../x"]:
            with self.subTest(bad=bad):
                with self.assertRaises(BackupError):
                    manager.restore(bad)

    def test_restore_missing_backup_raises(self) -> None:
        manager = BackupManager(self.paths)
        with self.assertRaises(BackupError):
            manager.restore("backup-20200101-000000")

    def test_dry_run_backup_writes_nothing(self) -> None:
        manager = BackupManager(self.paths)
        manager.create(label="dry", dry_run=True)
        self.assertEqual(manager.list_backups(), [])


class TestMonitor(TempHomeTestCase):
    def test_probe_closed_port(self) -> None:
        result = probe_port("127.0.0.1", 9, timeout=0.2)
        self.assertFalse(result.open)

    def test_probe_open_port(self) -> None:
        import socket
        import threading

        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("127.0.0.1", 0))
        port = server.getsockname()[1]
        server.listen(1)

        def accept_loop() -> None:
            try:
                conn, _ = server.accept()
                conn.close()
            except OSError:
                pass

        thread = threading.Thread(target=accept_loop, daemon=True)
        thread.start()
        try:
            result = probe_port("127.0.0.1", port, timeout=1.0)
            self.assertTrue(result.open)
        finally:
            server.close()

    def test_local_interfaces_returns_list(self) -> None:
        self.assertIsInstance(local_interfaces(), list)

    def test_scan_returns_report(self) -> None:
        monitor = Monitor(build_catalog())
        report = monitor.scan(["gitea"])
        self.assertEqual(len(report.findings), 1)
        self.assertEqual(report.findings[0]["service"], "gitea")

    def test_report_serialises(self) -> None:
        monitor = Monitor(build_catalog())
        report = monitor.scan(["gitea"])
        payload = json.dumps(report.to_dict())
        self.assertIn("findings", payload)


class TestServices(TempHomeTestCase):
    def test_catalog_has_expected_services(self) -> None:
        catalog = build_catalog()
        for name in ("gitea", "sshd", "devserver"):
            self.assertIn(name, catalog)
            self.assertEqual(catalog[name].name, name, "adapter name must match its key")

    def test_catalog_entries_are_distinct(self) -> None:
        catalog = build_catalog()
        self.assertEqual(len(catalog), 3)

    def test_gitea_detects_scope(self) -> None:
        catalog = build_catalog()
        scope = catalog["gitea"].current_scope()
        self.assertIn(scope, ("localhost", "lan", "any", "unknown"))

    def test_sshd_detects_scope(self) -> None:
        catalog = build_catalog()
        scope = catalog["sshd"].current_scope()
        self.assertIn(scope, ("localhost", "lan", "any", "unknown"))

    def test_invalid_scope_rejected(self) -> None:
        catalog = build_catalog()
        with self.assertRaises(ValueError):
            catalog["gitea"].apply_scope("nonsense")


class TestTheme(TempHomeTestCase):
    def test_disabled_theme_is_plain(self) -> None:
        theme = Theme(enabled=False)
        self.assertEqual(theme.gold("hello"), "hello")

    def test_enabled_theme_wraps_ansi(self) -> None:
        theme = Theme(enabled=True)
        self.assertIn("\033[", theme.gold("hello"))

    def test_banner_contains_identity(self) -> None:
        banner = Theme(enabled=False).banner()
        self.assertIn("Everbloom Firewall", banner)
        self.assertIn("CRU Guard", banner)
        self.assertIn("Cookie Runners United", banner)


class TestCli(TempHomeTestCase):
    """End-to-end CLI tests against the real entry point."""

    def setUp(self) -> None:
        super().setUp()
        self.root = Path(__file__).resolve().parent.parent
        self.runner = self.root / "cruguard"
        self.env = dict(os.environ)
        self.env["EVERBLOOM_FIREWALL_HOME"] = str(self.tmp)
        self.env["NO_COLOR"] = "1"
        # The engine lives in ../src — make it importable for the CLI subprocess.
        existing = self.env.get("PYTHONPATH", "")
        self.env["PYTHONPATH"] = f"{SRC}{os.pathsep}{existing}" if existing else str(SRC)

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-m", "everbloom_firewall", *args],
            capture_output=True,
            text=True,
            timeout=60,
            env=self.env,
            cwd=str(self.root),
            check=False,
        )

    def test_help_exits_zero(self) -> None:
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        for command in ("enable", "disable", "status", "allow", "deny", "delete",
                        "rules", "monitor", "audit", "reset", "profile"):
            self.assertIn(command, result.stdout)

    def test_version(self) -> None:
        result = self.run_cli("--version")
        self.assertEqual(result.returncode, 0)
        self.assertIn("CRU Guard", result.stdout)

    def test_status_runs(self) -> None:
        result = self.run_cli("status")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("CRU Guard", result.stdout)

    def test_dry_run_allow_writes_nothing(self) -> None:
        result = self.run_cli("--dry-run", "allow", "gitea", "--scope", "lan")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.paths.rules_file.exists())

    def test_allow_then_rules(self) -> None:
        result = self.run_cli("allow", "gitea", "--scope", "lan", "--ports", "3000")
        self.assertEqual(result.returncode, 0, result.stderr)
        rules = self.run_cli("rules")
        self.assertIn("gitea", rules.stdout)
        self.assertIn("r-0001", rules.stdout)

    def test_invalid_service_name_rejected(self) -> None:
        result = self.run_cli("allow", "Gitea; rm -rf /", "--scope", "lan")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(self.paths.rules_file.exists())

    def test_invalid_port_rejected(self) -> None:
        result = self.run_cli("allow", "gitea", "--scope", "lan", "--ports", "99999")
        self.assertEqual(result.returncode, 2)

    def test_delete_rule(self) -> None:
        self.run_cli("allow", "gitea", "--scope", "lan")
        result = self.run_cli("delete", "r-0001")
        self.assertEqual(result.returncode, 0, result.stderr)
        rules = self.run_cli("rules")
        self.assertNotIn("r-0001", rules.stdout)

    def test_delete_unknown_rule(self) -> None:
        result = self.run_cli("delete", "r-9999")
        self.assertEqual(result.returncode, 1)

    def test_audit_records_actions(self) -> None:
        self.run_cli("allow", "gitea", "--scope", "lan")
        result = self.run_cli("audit")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("allow-rule", result.stdout)

    def test_audit_verify(self) -> None:
        self.run_cli("allow", "gitea", "--scope", "lan")
        result = self.run_cli("audit", "--verify")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_profile_list(self) -> None:
        result = self.run_cli("profile", "list")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("cru", result.stdout)
        self.assertIn("termux", result.stdout)

    def test_profile_show(self) -> None:
        result = self.run_cli("profile", "show", "termux")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("localhost", result.stdout)

    def test_profile_unknown(self) -> None:
        result = self.run_cli("profile", "show", "nope")
        self.assertEqual(result.returncode, 1)

    def test_json_output_is_valid(self) -> None:
        result = self.run_cli("--json", "status")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertIn("services", payload)
        self.assertIn("limitations", payload)

    def test_status_states_limitation(self) -> None:
        result = self.run_cli("status")
        self.assertIn("USER-SPACE", result.stdout)
        self.assertIn("does not filter network packets", result.stdout)

    def test_backup_and_restore(self) -> None:
        self.run_cli("allow", "gitea", "--scope", "lan")
        backup = self.run_cli("backup")
        self.assertEqual(backup.returncode, 0, backup.stderr)
        listing = self.run_cli("--json", "restore")
        payload = json.loads(listing.stdout)
        self.assertTrue(payload["backups"])

    def test_reset_requires_confirmation_or_yes(self) -> None:
        self.run_cli("allow", "gitea", "--scope", "lan")
        result = self.run_cli("reset", "--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        rules = self.run_cli("rules")
        self.assertNotIn("r-0001", rules.stdout)

    def test_monitor_runs(self) -> None:
        result = self.run_cli("monitor", "--services", "gitea")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_enable_disable(self) -> None:
        self.assertEqual(self.run_cli("enable").returncode, 0)
        self.assertEqual(self.run_cli("disable").returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
