"""Oh My CookieRunners test suite.

Tests use temporary directories so real configs under ~/.hermes, ~/.pi, etc.
are never modified. Adapter tests are read-only (detect / read / validate).
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.ui import PALETTE, ui  # noqa: E402
from core.config_manager import ConfigManager, DEFAULTS  # noqa: E402
from core.backup_manager import BackupManager, HOME as BM_HOME  # noqa: E402
from core.profile_manager import ProfileManager  # noqa: E402
from core.plugin_manager import PluginManager  # noqa: E402
from adapters.hermes.hermes import HermesAdapter  # noqa: E402
from adapters.pi.pi import PiAdapter  # noqa: E402
from adapters.opencode.opencode import OpencodeAdapter  # noqa: E402
from adapters.xonsh.xonsh import XonshAdapter  # noqa: E402
from adapters.neovim.neovim import NeovimAdapter  # noqa: E402
from adapters.zsh.zsh import ZshAdapter  # noqa: E402


class TestUI(unittest.TestCase):
    def test_ui_methods_do_not_crash(self):
        ui.header("Test Title", "A subtitle")
        ui.panel("panel content", title="Panel Title")
        ui.success("success message")
        ui.error("error message")
        ui.warn("warn message")
        ui.info("info message")
        ui.table(["A", "B"], [["1", "2"], ["3", "4"]], title="Demo")
        with ui.status("working"):
            pass
        ui.rule("Section")
        self.assertTrue(ui.rich in (True, False))
        self.assertIn("royal_blue", PALETTE)


class TestConfigManager(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="omcr-config-"))
        self.cm = ConfigManager(config_dir=self.tmp)

    def test_load_uses_defaults(self):
        data = self.cm.load()
        self.assertEqual(data["default_profile"], "everbloom")
        self.assertEqual(data["active_profile"], "everbloom")
        self.assertIn("everbloom", data["installed_profiles"])
        self.assertTrue(self.cm.is_valid())

    def test_save_and_reload(self):
        self.cm.load()
        self.cm.set("theme", "gold")
        self.cm.add_profile("developer")
        self.cm.add_plugin("lily-assistant")
        path = self.cm.save()
        self.assertTrue(path.exists())

        cm2 = ConfigManager(config_dir=self.tmp)
        cm2.load()
        self.assertEqual(cm2.get("theme"), "gold")
        self.assertIn("developer", cm2.get("installed_profiles"))
        self.assertIn("lily-assistant", cm2.get("installed_plugins"))

    def test_validation_problems(self):
        self.cm.load()
        self.cm.set("active_profile", "nonexistent")
        problems = self.cm.validate()
        self.assertTrue(any("nonexistent" in p for p in problems))
        self.assertFalse(self.cm.is_valid())

    def test_add_remove_plugin(self):
        self.cm.load()
        self.cm.add_plugin("cookie-run-tools")
        self.cm.add_plugin("cookie-run-tools")  # duplicate, no error
        self.assertEqual(self.cm.get("installed_plugins").count("cookie-run-tools"), 1)
        self.cm.remove_plugin("cookie-run-tools")
        self.assertNotIn("cookie-run-tools", self.cm.get("installed_plugins"))

    def test_yaml_roundtrip(self):
        import yaml  # noqa: F401 - PyYAML installed
        self.cm.load()
        yaml_text = self.cm.to_yaml()
        self.assertIn("everbloom", yaml_text)
        loaded = ConfigManager.from_yaml(yaml_text)
        self.assertEqual(loaded["default_profile"], "everbloom")


class TestBackupManager(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="omcr-backup-"))
        self.bm = BackupManager(backup_root=self.tmp)
        self.home_tmp = Path(tempfile.mkdtemp(prefix="omcr-home-"))
        (self.home_tmp / "file.txt").write_text("hello", encoding="utf-8")
        (self.home_tmp / "subdir").mkdir()
        (self.home_tmp / "subdir" / "nested.txt").write_text("nested", encoding="utf-8")

    def test_create_and_list(self):
        created = self.bm.create_backup(
            [self.home_tmp / "file.txt", self.home_tmp / "subdir"], label="test"
        )
        self.assertIsNotNone(created)
        self.assertTrue(created.exists())
        self.assertTrue((created / "meta.json").exists())
        backs = self.bm.list_backups()
        self.assertEqual(len(backs), 1)
        meta = self.bm.describe(backs[0])
        self.assertEqual(meta["label"], "test")

    def test_dry_run_creates_nothing(self):
        before = len(self.bm.list_backups())
        self.bm.create_backup([self.home_tmp / "file.txt"], label="dry", dry_run=True)
        self.assertEqual(len(self.bm.list_backups()), before)

    def test_restore_dry_run(self):
        self.bm.create_backup([self.home_tmp / "file.txt"], label="restore-test")
        backs = self.bm.list_backups()
        restore_tmp = Path(tempfile.mkdtemp(prefix="omcr-restore-"))
        ok = self.bm.restore(backs[0], target_home=restore_tmp, dry_run=True)
        self.assertTrue(ok)
        # Dry-run must not write anything to target_home.
        self.assertFalse((restore_tmp / "file.txt").exists())


class TestProfileManager(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="omcr-profile-"))
        profiles_dir = self.tmp / "profiles"
        installed_dir = self.tmp / "installed_profiles"
        profiles_dir.mkdir()
        installed_dir.mkdir()
        # Bundle a couple of profiles.
        for name in ("everbloom", "minimal"):
            pdir = profiles_dir / name
            pdir.mkdir()
            (pdir / "profile.json").write_text(
                json.dumps(
                    {
                        "name": name,
                        "description": f"{name} profile",
                        "theme": "everbloom",
                        "adapters": ["hermes"],
                        "default_plugins": [],
                        "config_overlays": {},
                    }
                ),
                encoding="utf-8",
            )
        config = ConfigManager(config_dir=self.tmp / "config")
        config.load()
        config.data["installed_profiles"] = ["everbloom", "minimal"]
        config.save()
        backup = BackupManager(backup_root=self.tmp / "backups")
        self.pm = ProfileManager(
            profiles_dir=profiles_dir, installed_dir=installed_dir, config=config, backup=backup
        )

    def test_list_profiles(self):
        names = self.pm.list_profiles()
        self.assertIn("everbloom", names)
        self.assertIn("minimal", names)

    def test_load_and_switch_dry_run(self):
        prof = self.pm.load_profile("everbloom")
        self.assertIsNotNone(prof)
        self.assertEqual(prof["name"], "everbloom")
        ok = self.pm.switch("everbloom", dry_run=True)
        self.assertTrue(ok)

    def test_switch_real(self):
        ok = self.pm.switch("minimal", dry_run=False, approve_overwrite=True)
        self.assertTrue(ok)
        self.assertEqual(self.pm.current(), "minimal")
        self.assertEqual(self.cm_active_profile(), "minimal")

    def cm_active_profile(self):
        return self.pm.config.get("active_profile")


class TestPluginManager(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="omcr-plugin-"))
        plugins_dir = self.tmp / "plugins"
        installed_dir = self.tmp / "installed_plugins"
        marketplace_file = self.tmp / "marketplace.json"
        plugins_dir.mkdir()
        installed_dir.mkdir()
        # Built-in-style registry with one local plugin bundle.
        lily = plugins_dir / "lily-assistant"
        lily.mkdir()
        (lily / "manifest.json").write_text(
            json.dumps(
                {
                    "name": "lily-assistant",
                    "version": "1.0.0",
                    "description": "PureLily assistant",
                    "adapter": "hermes",
                    "hooks": {},
                    "files": ["manifest.json"],
                }
            ),
            encoding="utf-8",
        )
        registry = {
            "lily-assistant": {"source": "builtin", "description": "PureLily assistant"},
            "cookie-run-tools": {"source": "builtin", "description": "Cookie Run tools"},
        }
        marketplace_file.write_text(json.dumps(registry), encoding="utf-8")
        config = ConfigManager(config_dir=self.tmp / "config")
        config.load()
        backup = BackupManager(backup_root=self.tmp / "backups")
        self.plm = PluginManager(
            plugins_dir=plugins_dir,
            installed_dir=installed_dir,
            marketplace_file=marketplace_file,
            config=config,
            backup=backup,
        )

    def test_load_marketplace(self):
        reg = self.plm.load_marketplace()
        self.assertIn("lily-assistant", reg)
        self.assertIn("cookie-run-tools", reg)

    def test_list_plugins(self):
        plugins = self.plm.list_plugins()
        names = {p["name"] for p in plugins}
        self.assertEqual(names, {"lily-assistant", "cookie-run-tools", "everbloom-theme"})
        self.assertFalse(self.plm.is_installed("lily-assistant"))

    def test_install_and_remove(self):
        self.plm.install("lily-assistant", dry_run=False, approve_overwrite=True)
        self.assertTrue(self.plm.is_installed("lily-assistant"))
        self.assertEqual(self.plm._installed_version("lily-assistant"), "1.0.0")
        self.assertIn("lily-assistant", self.plm.config.get("installed_plugins"))

        installed_only = self.plm.list_plugins(installed_only=True)
        self.assertEqual(len(installed_only), 1)
        self.assertEqual(installed_only[0]["name"], "lily-assistant")

        self.plm.remove("lily-assistant", dry_run=False, approve_overwrite=True)
        self.assertFalse(self.plm.is_installed("lily-assistant"))
        self.assertNotIn("lily-assistant", self.plm.config.get("installed_plugins"))

    def test_install_dry_run_writes_nothing(self):
        self.plm.install("cookie-run-tools", dry_run=True)
        self.assertFalse(self.plm.is_installed("cookie-run-tools"))


class TestAdaptersReadOnly(unittest.TestCase):
    """detect / read / validate never modify anything."""

    def test_hermes(self):
        a = HermesAdapter()
        self.assertIsInstance(a.detect(), bool)
        data = a.read()
        self.assertIn("detected", data)
        # Secrets must never leak into display output.
        text = json.dumps(data)
        self.assertNotIn("nvapi-", text)
        self.assertNotIn("password_hash", text)
        self.assertIsInstance(a.validate(), list)

    def test_pi(self):
        a = PiAdapter()
        self.assertIsInstance(a.detect(), bool)
        data = a.read()
        self.assertIn("detected", data)
        self.assertIsInstance(a.validate(), list)

    def test_opencode(self):
        a = OpencodeAdapter()
        self.assertIsInstance(a.detect(), bool)
        data = a.read()
        self.assertIn("detected", data)
        self.assertIsInstance(a.validate(), list)

    def test_xonsh(self):
        a = XonshAdapter()
        self.assertIsInstance(a.detect(), bool)
        data = a.read()
        self.assertIn("detected", data)
        self.assertIsInstance(a.validate(), list)

    def test_neovim(self):
        a = NeovimAdapter()
        self.assertIsInstance(a.detect(), bool)
        data = a.read()
        self.assertIn("detected", data)
        self.assertIsInstance(a.validate(), list)

    def test_zsh(self):
        a = ZshAdapter()
        self.assertIsInstance(a.detect(), bool)
        data = a.read()
        self.assertIn("detected", data)
        self.assertIsInstance(a.validate(), list)


if __name__ == "__main__":
    unittest.main()
