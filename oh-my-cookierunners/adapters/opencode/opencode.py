"""OpenCode adapter for Oh My CookieRunners.

Manages ~/.config/opencode/service.json and the agent definitions under
~/.config/opencode/agents/. Reads/writes JSON service config; agent
markdown files are listed but never rewritten by OMCR.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from adapters.base import Adapter, redact
from core.backup_manager import BackupManager
from core.ui import ui

OPENCODE_CONFIG = Path.home() / ".config" / "opencode"
OPENCODE_SERVICE = OPENCODE_CONFIG / "service.json"
OPENCODE_AGENTS = OPENCODE_CONFIG / "agents"


class OpencodeAdapter(Adapter):
    name = "opencode"

    def __init__(self, backup: Optional[BackupManager] = None, dry_run: bool = False) -> None:
        super().__init__(backup=backup, dry_run=dry_run)

    def detect(self) -> bool:
        return OPENCODE_CONFIG.is_dir()

    def read(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {"detected": self.detect()}
        if not self.detect():
            return data
        service: Dict[str, Any] = {}
        if OPENCODE_SERVICE.exists():
            try:
                service = json.loads(OPENCODE_SERVICE.read_text(encoding="utf-8"))
            except Exception as exc:
                ui.warn(f"Could not parse OpenCode service.json: {exc}")
        agents = []
        if OPENCODE_AGENTS.is_dir():
            agents = sorted(p.name for p in OPENCODE_AGENTS.iterdir() if p.is_file())
        data["service"] = redact(json.dumps(service)) if service else {}
        data["agents"] = agents
        return data

    def write(self, data: Dict[str, Any], approve: bool = False) -> bool:
        if not self._require_approval(f"write OpenCode service ({OPENCODE_SERVICE})", approve):
            return False
        if not self.detect():
            ui.error("OpenCode config directory not detected; cannot write.")
            return False
        if not self.dry_run:
            self.backup.create_backup([OPENCODE_SERVICE], label="opencode-write")
        service: Dict[str, Any] = {}
        if OPENCODE_SERVICE.exists():
            try:
                service = json.loads(OPENCODE_SERVICE.read_text(encoding="utf-8"))
            except Exception:
                service = {}
        service.update(data.get("service", {}))
        OPENCODE_SERVICE.write_text(json.dumps(service, indent=2) + "\n", encoding="utf-8")
        ui.success(f"OpenCode service updated ({OPENCODE_SERVICE})")
        return True

    def apply_theme(self, theme_name: str = "everbloom", approve: bool = False) -> bool:
        # OpenCode has no theme setting in service.json; record intent.
        ui.info(f"OpenCode theme '{theme_name}' handled by the Everbloom profile's agent files.")
        return True

    def validate(self) -> List[str]:
        problems: List[str] = []
        if not self.detect():
            problems.append("OpenCode config directory not found")
        if not OPENCODE_SERVICE.exists():
            problems.append("OpenCode service.json missing")
        return problems


__all__ = ["OpencodeAdapter", "OPENCODE_CONFIG", "OPENCODE_SERVICE"]
