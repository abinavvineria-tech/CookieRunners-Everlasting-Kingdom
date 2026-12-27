"""Profile manager for Oh My CookieRunners.

A profile is a named bundle under profiles/<name>/ containing:

  profile.json        name, description, theme, adapters, default plugins,
                      config overlays applied when the profile is active
  adapters/           per-adapter config snippets to merge when active
  theme/              optional theme overrides

Switching a profile writes the overlays into the active OMCR config and
records the active profile. The default profile is Everbloom.
"""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path
from typing import Any, Dict, Optional

from core.backup_manager import BackupManager
from core.config_manager import ConfigManager
from core.ui import ui

PROFILES_DIR = Path(__file__).resolve().parents[1] / "profiles"
INSTALLED_PROFILES_DIR = Path.home() / ".omcr" / "profiles"


class ProfileManager:
    def __init__(
        self,
        profiles_dir: Optional[Path] = None,
        installed_dir: Optional[Path] = None,
        config: Optional[ConfigManager] = None,
        backup: Optional[BackupManager] = None,
    ) -> None:
        self.profiles_dir = profiles_dir or PROFILES_DIR
        self.installed_dir = installed_dir or INSTALLED_PROFILES_DIR
        self.config = config or ConfigManager()
        self.backup = backup or BackupManager()

    # ------------------------------------------------------------------ list
    def list_profiles(self) -> list[str]:
        """All profiles available (bundled + installed)."""
        names = set()
        if self.profiles_dir.exists():
            for d in self.profiles_dir.iterdir():
                if d.is_dir() and (d / "profile.json").exists():
                    names.add(d.name)
        if self.installed_dir.exists():
            for d in self.installed_dir.iterdir():
                if d.is_dir() and (d / "profile.json").exists():
                    names.add(d.name)
        return sorted(names)

    def profile_path(self, name: str) -> Optional[Path]:
        for base in (self.profiles_dir, self.installed_dir):
            p = base / name / "profile.json"
            if p.exists():
                return p
        return None

    def load_profile(self, name: str) -> Optional[Dict[str, Any]]:
        p = self.profile_path(name)
        if not p:
            ui.error(f"Profile not found: {name}")
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            ui.error(f"Could not read profile {name}: {exc}")
            return None

    # ------------------------------------------------------------------ switch
    def switch(self, name: str, dry_run: bool = False, approve_overwrite: bool = False) -> bool:
        profile = self.load_profile(name)
        if not profile:
            return False

        if dry_run:
            ui.info(f"[dry-run] would switch to profile '{name}'")
            ui.info(f"[dry-run]   theme: {profile.get('theme')}")
            ui.info(f"[dry-run]   adapters: {profile.get('adapters')}")
            ui.info(f"[dry-run]   default plugins: {profile.get('default_plugins', [])}")
            return True

        # Back up current config before applying a new profile.
        if self.config.data.get("auto_backup", True):
            self.backup.create_backup([self.config.config_file], label="profile-switch", dry_run=False)

        # Apply overlays into config.
        overlays = profile.get("config_overlays", {}) or {}
        for key, value in overlays.items():
            self.config.set(key, value)

        self.config.set("active_profile", name)
        self.config.add_profile(name)

        theme = profile.get("theme")
        if theme:
            self.config.set("theme", theme)

        adapters = profile.get("adapters")
        if isinstance(adapters, list):
            self.config.set("enabled_adapters", adapters)

        for plugin in profile.get("default_plugins", []):
            self.config.add_plugin(plugin)

        # Apply adapter config snippets bundled with the profile.
        self._apply_adapter_snippets(name, profile, approve_overwrite=approve_overwrite)

        self.config.save()
        ui.success(f"Switched to profile '{name}' ({profile.get('description', '')})")
        return True

    def _apply_adapter_snippets(
        self, name: str, profile: Dict[str, Any], approve_overwrite: bool
    ) -> None:
        snippets_dir = self.profiles_dir / name / "adapters"
        if not snippets_dir.exists():
            snippets_dir = self.installed_dir / name / "adapters"
        if not snippets_dir.exists():
            return
        for snippet in snippets_dir.iterdir():
            if not snippet.is_file():
                continue
            target = Path.home() / snippet.name  # e.g. ~/.zshrc-ish, adapter decides
            ui.info(f"Profile adapter snippet: {snippet} (adapter must apply it)")

    # ------------------------------------------------------------------ current
    def current(self) -> str:
        return self.config.get("active_profile", self.config.get("default_profile", "everbloom"))


__all__ = ["ProfileManager", "PROFILES_DIR", "INSTALLED_PROFILES_DIR"]
