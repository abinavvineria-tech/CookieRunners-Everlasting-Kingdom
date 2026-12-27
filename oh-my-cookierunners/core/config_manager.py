"""Configuration manager for Oh My CookieRunners.

Owns ~/.omcr/config.json: default profile, installed profiles/plugins,
enabled adapters, theme, and safety flags (auto_backup, dry_run).

JSON is used by default so OMCR never requires PyYAML; a YAML export/import
option is offered when PyYAML is installed.
"""

from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path
from typing import Any, Dict, Optional

from core.ui import ui

try:  # Optional YAML support for humans who hand-edit configs.
    import yaml  # type: ignore

    _YAML = True
except Exception:  # pragma: no cover - PyYAML is optional.
    _YAML = False

CONFIG_DIR = Path.home() / ".omcr"
CONFIG_FILE = CONFIG_DIR / "config.json"
BACKUPS_DIR = CONFIG_DIR / "backups"
SCHEMA_VERSION = 1

DEFAULTS: Dict[str, Any] = {
    "schema_version": SCHEMA_VERSION,
    "default_profile": "everbloom",
    "installed_profiles": ["everbloom"],
    "active_profile": "everbloom",
    "installed_plugins": [],
    "enabled_adapters": ["hermes", "pi", "opencode", "xonsh", "neovim"],
    "theme": "everbloom",
    "auto_backup": True,
    "dry_run": False,
    "never_overwrite_without_approval": True,
    "created_at": None,
}


class ConfigManager:
    """Reads, validates and persists OMCR configuration."""

    def __init__(self, config_dir: Optional[Path] = None) -> None:
        self.config_dir = config_dir or CONFIG_DIR
        self.config_file = self.config_dir / "config.json"
        self.backups_dir = self.config_dir / "backups"
        self.data: Dict[str, Any] = dict(DEFAULTS)
        self._loaded = False

    # ------------------------------------------------------------------ load/save
    def load(self) -> Dict[str, Any]:
        """Load config from disk, merging with defaults. Missing keys keep defaults."""
        if self.config_file.exists():
            try:
                text = self.config_file.read_text(encoding="utf-8")
                loaded = json.loads(text)
                if isinstance(loaded, dict):
                    merged = dict(DEFAULTS)
                    merged.update(loaded)
                    # Ensure list defaults are present if missing in file.
                    for key in ("installed_profiles", "installed_plugins", "enabled_adapters"):
                        if not isinstance(merged.get(key), list):
                            merged[key] = DEFAULTS[key]
                    self.data = merged
            except (json.JSONDecodeError, OSError) as exc:
                ui.warn(f"Could not read config ({exc}); using defaults.")
        self.data.setdefault("created_at", self.data.get("created_at") or int(time.time()))
        self._loaded = True
        return self.data

    def save(self) -> Path:
        """Persist current config to disk (with a timestamped backup first)."""
        self.config_dir.mkdir(parents=True, exist_ok=True)
        if self.config_file.exists() and self.data.get("auto_backup", True):
            self.backups_dir.mkdir(parents=True, exist_ok=True)
            stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
            shutil.copy2(self.config_file, self.backups_dir / f"config.{stamp}.json.bak")
        self.config_file.write_text(
            json.dumps(self.data, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        return self.config_file

    # ------------------------------------------------------------------ get/set
    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self.data[key] = value

    def add_profile(self, profile: str) -> None:
        profiles = self.data.setdefault("installed_profiles", [])
        if profile not in profiles:
            profiles.append(profile)

    def add_plugin(self, plugin: str) -> None:
        plugins = self.data.setdefault("installed_plugins", [])
        if plugin not in plugins:
            plugins.append(plugin)

    def remove_plugin(self, plugin: str) -> None:
        plugins = self.data.setdefault("installed_plugins", [])
        self.data["installed_plugins"] = [p for p in plugins if p != plugin]

    # ------------------------------------------------------------------ validation
    def validate(self) -> list[str]:
        """Return a list of validation problems (empty = valid)."""
        problems: list[str] = []
        active = self.data.get("active_profile")
        installed = self.data.get("installed_profiles", [])
        if active and active not in installed:
            problems.append(f"active profile '{active}' is not in installed_profiles")
        default = self.data.get("default_profile")
        if default and default not in installed:
            problems.append(f"default profile '{default}' is not in installed_profiles")
        if not isinstance(self.data.get("installed_plugins"), list):
            problems.append("installed_plugins must be a list")
        if not isinstance(self.data.get("enabled_adapters"), list):
            problems.append("enabled_adapters must be a list")
        return problems

    def is_valid(self) -> bool:
        return len(self.validate()) == 0

    # ------------------------------------------------------------------ YAML helpers
    def to_yaml(self) -> str:
        if not _YAML:
            raise RuntimeError("PyYAML is not installed; cannot export YAML.")
        import yaml as _yaml

        return _yaml.safe_dump(self.data, sort_keys=True)

    @classmethod
    def from_yaml(cls, text: str) -> Dict[str, Any]:
        if not _YAML:
            raise RuntimeError("PyYAML is not installed; cannot import YAML.")
        import yaml as _yaml

        loaded = _yaml.safe_load(text)
        if not isinstance(loaded, dict):
            raise ValueError("YAML config must be a mapping at the top level.")
        return loaded


__all__ = ["ConfigManager", "CONFIG_DIR", "CONFIG_FILE", "DEFAULTS", "SCHEMA_VERSION"]
