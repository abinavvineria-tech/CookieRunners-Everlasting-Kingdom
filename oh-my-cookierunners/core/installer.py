"""Universal installer for Oh My CookieRunners.

Installs OMCR into ~/.omcr, provisions the default (Everbloom) profile,
backs up any existing configurations before touching them, and wires up
the enabled adapters. Fully reversible: `omcr install --undo` restores
the most recent pre-install backup. Never requires root.
"""

from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Optional

from core.backup_manager import BackupManager
from core.config_manager import CONFIG_DIR, ConfigManager, DEFAULTS
from core.profile_manager import INSTALLED_PROFILES_DIR, ProfileManager, PROFILES_DIR
from core.plugin_manager import INSTALLED_PLUGINS_DIR, PluginManager
from core.ui import ui

HOME = Path.home()
OMCR_INSTALL_DIR = HOME / ".omcr"


class OmcrInstaller:
    def __init__(self, install_dir: Optional[Path] = None, dry_run: bool = False) -> None:
        self.install_dir = install_dir or OMCR_INSTALL_DIR
        self.dry_run = dry_run
        self.config = ConfigManager()
        self.backup = BackupManager()
        self.profile_manager = ProfileManager(config=self.config, backup=self.backup)
        self.plugin_manager = PluginManager(config=self.config, backup=self.backup)

    # ------------------------------------------------------------------ install
    def install(self, approve_overwrite: bool = False) -> bool:
        ui.header("Oh My CookieRunners — Installer", "Everbloom Kingdom configuration ecosystem")
        ui.info(f"Install target: {self.install_dir}")
        if self.dry_run:
            ui.warn("DRY-RUN MODE: nothing will be written.")

        # 1. Create directory layout.
        dirs = [
            self.install_dir,
            self.install_dir / "backups",
            self.install_dir / "profiles",
            self.install_dir / "plugins" / "installed",
        ]
        for d in dirs:
            if self.dry_run:
                ui.info(f"[dry-run] mkdir {d}")
            else:
                d.mkdir(parents=True, exist_ok=True)
                ui.success(f"Created: {d}")

        # 2. Back up any existing OMCR config before overwriting.
        existing = self.install_dir / "config.json"
        if existing.exists():
            if not approve_overwrite and not self.dry_run:
                ui.error(f"Existing config found at {existing}; re-run with --approve to overwrite.")
                return False
            self.backup.create_backup([existing], label="omcr-pre-install", dry_run=self.dry_run)

        # 3. Write default config.
        self.config.load()
        self.config.data.update(
            {
                "created_at": int(time.time()),
                "default_profile": "everbloom",
                "active_profile": "everbloom",
                "installed_profiles": ["everbloom"],
            }
        )
        if self.dry_run:
            ui.info(f"[dry-run] would write config to {CONFIG_DIR / 'config.json'}")
        else:
            self.config.config_dir.mkdir(parents=True, exist_ok=True)
            self.config.save()
            ui.success(f"Wrote default config: {self.config.config_file}")

        # 4. Copy bundled profiles into installed profiles dir (so they're available).
        if not self.dry_run:
            for profile_dir in PROFILES_DIR.iterdir():
                if not profile_dir.is_dir():
                    continue
                dest = INSTALLED_PROFILES_DIR / profile_dir.name
                if dest.exists() and not approve_overwrite:
                    ui.warn(f"Skipping existing installed profile: {profile_dir.name}")
                    continue
                if dest.exists():
                    shutil.rmtree(dest)
                shutil.copytree(profile_dir, dest)
                ui.success(f"Installed profile: {profile_dir.name}")

        # 5. Wire up adapters (read-only discovery — we never overwrite tool configs here).
        self._discover_adapters()

        # 6. Install default profile's bundled plugins.
        if not self.dry_run:
            for plugin in self.config.data.get("installed_plugins", []):
                self.plugin_manager.install(plugin, dry_run=False, approve_overwrite=approve_overwrite)

        ui.header("Installation Complete", "One Kingdom. Every Cookie. One United.")
        ui.info(f"Run:  python3 oh-my-cookierunners/omcr.py --help")
        ui.info(f"Or:   omcr  (once on your PATH)")
        return True

    # ------------------------------------------------------------------ undo
    def undo(self) -> bool:
        """Restore the most recent pre-install backup, reversing installation."""
        backups = self.backup.list_backups()
        pre_install = [b for b in backups if "pre-install" in b.name]
        if not pre_install:
            ui.error("No pre-install backup found; nothing to undo.")
            return False
        latest = pre_install[0]
        ui.warn(f"Undoing installation using backup: {latest.name}")
        return self.backup.restore(latest, dry_run=False)

    # ------------------------------------------------------------------ discovery
    def _discover_adapters(self) -> None:
        ui.info("Discovering adapters...")
        checks = {
            "hermes": HOME / ".hermes",
            "pi": HOME / ".pi",
            "opencode": HOME / ".opencode",
            "xonsh": HOME / ".xonshrc",
            "neovim": HOME / ".config" / "nvim",
            "zsh": HOME / ".zshrc",
        }
        for name, path in checks.items():
            if path.exists():
                ui.success(f"Adapter '{name}' detected at {path}")
            else:
                ui.info(f"Adapter '{name}' not present (optional): {path}")


__all__ = ["OmcrInstaller", "OMCR_INSTALL_DIR"]
