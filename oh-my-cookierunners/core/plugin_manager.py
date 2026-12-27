"""Plugin manager for Oh My CookieRunners.

Plugins live under plugins/<name>/ with a manifest.json:

  {
    "name": "lily-assistant",
    "version": "1.0.0",
    "description": "PureLily-focused assistant commands",
    "adapter": "hermes",
    "hooks": {"install": "install.sh", "remove": "remove.sh"},
    "files": ["lily_assistant.py"]
  }

A plugin marketplace is a registry JSON (marketplace.json) listing plugin
name -> source (git URL or directory). OMCR ships a local built-in registry
and can be pointed at community registries.

Installed plugins are copied to ~/.omcr/plugins/installed/<name> and
registered in OMCR config under installed_plugins.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, Optional

from core.backup_manager import BackupManager
from core.config_manager import ConfigManager
from core.ui import ui

PLUGINS_DIR = Path(__file__).resolve().parents[1] / "plugins"
INSTALLED_PLUGINS_DIR = Path.home() / ".omcr" / "plugins" / "installed"
MARKETPLACE_FILE = Path.home() / ".omcr" / "marketplace.json"

BUILTIN_MARKETPLACE: Dict[str, Dict[str, str]] = {
    "lily-assistant": {"source": "builtin", "description": "PureLily-focused assistant commands"},
    "cookie-run-tools": {"source": "builtin", "description": "Cookie Run kingdom & event tooling"},
    "everbloom-theme": {"source": "builtin", "description": "Everbloom royal-blue/gold theme assets"},
}


class PluginManager:
    def __init__(
        self,
        plugins_dir: Optional[Path] = None,
        installed_dir: Optional[Path] = None,
        marketplace_file: Optional[Path] = None,
        config: Optional[ConfigManager] = None,
        backup: Optional[BackupManager] = None,
    ) -> None:
        self.plugins_dir = plugins_dir or PLUGINS_DIR
        self.installed_dir = installed_dir or INSTALLED_PLUGINS_DIR
        self.marketplace_file = marketplace_file or MARKETPLACE_FILE
        self.config = config or ConfigManager()
        self.backup = backup or BackupManager()
        self.installed_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ marketplace
    def load_marketplace(self) -> Dict[str, Dict[str, str]]:
        registry = dict(BUILTIN_MARKETPLACE)
        if self.marketplace_file.exists():
            try:
                community = json.loads(self.marketplace_file.read_text(encoding="utf-8"))
                if isinstance(community, dict):
                    registry.update(community)
            except (json.JSONDecodeError, OSError) as exc:
                ui.warn(f"Could not read marketplace registry: {exc}")
        return registry

    # ------------------------------------------------------------------ list
    def list_plugins(self, installed_only: bool = False) -> list[Dict[str, Any]]:
        registry = self.load_marketplace()
        results = []
        for name, info in registry.items():
            installed = self.is_installed(name)
            if installed_only and not installed:
                continue
            results.append(
                {
                    "name": name,
                    "version": self._installed_version(name),
                    "description": info.get("description", ""),
                    "source": info.get("source", ""),
                    "installed": installed,
                }
            )
        results.sort(key=lambda p: (not p["installed"], p["name"]))
        return results

    def is_installed(self, name: str) -> bool:
        return (self.installed_dir / name / "manifest.json").exists()

    def _installed_version(self, name: str) -> str:
        manifest = self.installed_dir / name / "manifest.json"
        if manifest.exists():
            try:
                return json.loads(manifest.read_text(encoding="utf-8")).get("version", "?")
            except Exception:
                return "?"
        return "-"

    # ------------------------------------------------------------------ install/remove
    def install(self, name: str, dry_run: bool = False, approve_overwrite: bool = False) -> bool:
        registry = self.load_marketplace()
        if name not in registry:
            ui.error(f"Plugin not found in marketplace: {name}")
            return False

        if self.is_installed(name):
            ui.warn(f"Plugin already installed: {name}")
            return True

        source_info = registry[name]
        source = source_info.get("source", "builtin")

        if dry_run:
            ui.info(f"[dry-run] would install plugin '{name}' from {source}")
            return True

        # Back up config before registering a new plugin.
        if self.config.data.get("auto_backup", True):
            self.backup.create_backup([self.config.config_file], label="plugin-install", dry_run=False)

        plugin_src = self.plugins_dir / name
        if not plugin_src.exists():
            ui.error(f"Plugin bundle not found locally: {plugin_src}")
            return False

        dest = self.installed_dir / name
        if dest.exists() and not approve_overwrite:
            ui.error(f"Plugin install target exists (needs approval to overwrite): {dest}")
            return False
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(plugin_src, dest)

        manifest_path = dest / "manifest.json"
        manifest = {}
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        # Run install hook if present.
        hook = (manifest.get("hooks") or {}).get("install")
        if hook:
            hook_path = dest / hook
            if hook_path.exists():
                ui.info(f"Running install hook for '{name}'...")
                self._run_hook(hook_path, dest)

        self.config.add_plugin(name)
        self.config.save()
        ui.success(f"Installed plugin '{name}' v{manifest.get('version', '?')}")
        return True

    def remove(self, name: str, dry_run: bool = False, approve_overwrite: bool = False) -> bool:
        if not self.is_installed(name):
            ui.warn(f"Plugin not installed: {name}")
            return True

        if dry_run:
            ui.info(f"[dry-run] would remove plugin '{name}'")
            return True

        dest = self.installed_dir / name
        manifest_path = dest / "manifest.json"
        manifest = {}
        if manifest_path.exists():
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            except Exception:
                pass

        # Run remove hook if present.
        hook = (manifest.get("hooks") or {}).get("remove")
        if hook:
            hook_path = dest / hook
            if hook_path.exists():
                ui.info(f"Running remove hook for '{name}'...")
                self._run_hook(hook_path, dest)

        if dest.exists():
            shutil.rmtree(dest)

        self.config.remove_plugin(name)
        self.config.save()
        ui.success(f"Removed plugin '{name}'")
        return True

    # ------------------------------------------------------------------ hooks
    def _run_hook(self, hook_path: Path, cwd: Path) -> int:
        try:
            result = subprocess.run(
                ["sh", str(hook_path)], cwd=cwd, capture_output=True, text=True, timeout=120
            )
            if result.stdout:
                for line in result.stdout.splitlines():
                    if line.strip():
                        ui.info(f"[hook] {line}")
            if result.returncode != 0:
                ui.warn(f"Install hook exited {result.returncode}")
                if result.stderr:
                    for line in result.stderr.splitlines():
                        if line.strip():
                            ui.warn(f"[hook] {line}")
            return result.returncode
        except Exception as exc:
            ui.error(f"Hook failed: {exc}")
            return 1


__all__ = ["PluginManager", "PLUGINS_DIR", "INSTALLED_PLUGINS_DIR", "BUILTIN_MARKETPLACE"]
