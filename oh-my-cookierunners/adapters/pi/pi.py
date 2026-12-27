"""Pi Coding Agent adapter for Oh My CookieRunners.

Manages ~/.pi/agent/settings.json and the Everbloom theme at
~/.pi/agent/themes/Everbloom.json. JSON-only; no secrets are exposed.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from adapters.base import Adapter, redact
from core.backup_manager import BackupManager
from core.ui import ui

PI_AGENT = Path.home() / ".pi" / "agent"
PI_SETTINGS = PI_AGENT / "settings.json"
PI_THEME = PI_AGENT / "themes" / "Everbloom.json"


class PiAdapter(Adapter):
    name = "pi"

    def __init__(self, backup: Optional[BackupManager] = None, dry_run: bool = False) -> None:
        super().__init__(backup=backup, dry_run=dry_run)

    def detect(self) -> bool:
        return PI_AGENT.is_dir()

    def read(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {"detected": self.detect()}
        if not self.detect():
            return data
        settings: Dict[str, Any] = {}
        if PI_SETTINGS.exists():
            try:
                settings = json.loads(PI_SETTINGS.read_text(encoding="utf-8"))
            except Exception as exc:
                ui.warn(f"Could not parse Pi settings: {exc}")
        data["settings"] = redact(json.dumps(settings)) if settings else {}
        data["theme_file"] = str(PI_THEME)
        data["theme_exists"] = PI_THEME.exists()
        return data

    def write(self, data: Dict[str, Any], approve: bool = False) -> bool:
        if not self._require_approval(f"write Pi settings ({PI_SETTINGS})", approve):
            return False
        if not self.detect():
            ui.error("Pi agent directory not detected; cannot write.")
            return False
        if not self.dry_run:
            self.backup.create_backup([PI_SETTINGS], label="pi-write")
        settings: Dict[str, Any] = {}
        if PI_SETTINGS.exists():
            try:
                settings = json.loads(PI_SETTINGS.read_text(encoding="utf-8"))
            except Exception:
                settings = {}
        settings.update(data.get("settings", {}))
        PI_SETTINGS.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
        ui.success(f"Pi settings updated ({PI_SETTINGS})")
        return True

    def apply_theme(self, theme_name: str = "everbloom", approve: bool = False) -> bool:
        if not self._require_approval(f"set Pi theme to '{theme_name}'", approve):
            return False
        return self.write({"settings": {"theme": theme_name}}, approve=True)

    def validate(self) -> List[str]:
        problems: List[str] = []
        if not self.detect():
            problems.append("Pi agent directory not found")
        if not PI_SETTINGS.exists():
            problems.append("Pi settings.json missing")
        return problems


__all__ = ["PiAdapter", "PI_AGENT", "PI_SETTINGS", "PI_THEME"]
