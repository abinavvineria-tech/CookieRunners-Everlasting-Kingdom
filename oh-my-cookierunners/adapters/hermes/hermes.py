"""Hermes Agent adapter for Oh My CookieRunners.

Manages the Everbloom Hermes profile at ~/.hermes/profiles/everbloom/:

  config.yaml   agent/model/telemetry/platform settings (redacted on display)
  profile.yaml  profile description (PureLily centered)

Never reads, writes, or logs .env secrets. All writes require approval and
are backed up first.
"""

from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import yaml  # type: ignore

    _YAML = True
except Exception:  # pragma: no cover - PyYAML is optional but installed here.
    _YAML = False

from adapters.base import Adapter, redact, SECRET_KEY_RE, SECRET_VALUE_RE
from core.backup_manager import BackupManager
from core.ui import ui

HERMES_ROOT = Path.home() / ".hermes"
EVERBLOOM_PROFILE = HERMES_ROOT / "profiles" / "everbloom"
CONFIG_FILE = EVERBLOOM_PROFILE / "config.yaml"
PROFILE_FILE = EVERBLOOM_PROFILE / "profile.yaml"
ENV_FILE = EVERBLOOM_PROFILE / ".env"


class HermesAdapter(Adapter):
    name = "hermes"

    def __init__(self, backup: Optional[BackupManager] = None, dry_run: bool = False) -> None:
        super().__init__(backup=backup, dry_run=dry_run)
        self.config_file = CONFIG_FILE
        self.profile_file = PROFILE_FILE

    # ------------------------------------------------------------------ detect
    def detect(self) -> bool:
        return EVERBLOOM_PROFILE.is_dir()

    # ------------------------------------------------------------------ read
    def read(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {"detected": self.detect()}
        if not self.detect():
            return data
        config_text = self._safe_read_text(self.config_file)
        profile_text = self._safe_read_text(self.profile_file)
        env_present = ENV_FILE.exists()

        cfg: Dict[str, Any] = {}
        if config_text and _YAML:
            try:
                cfg = yaml.safe_load(config_text) or {}
            except Exception as exc:
                ui.warn(f"Could not parse hermes config.yaml: {exc}")
                cfg = {}
        # Redact any secret-looking values before returning.
        cfg = self._redact_secrets(cfg)
        data["config"] = cfg
        data["profile_description"] = (profile_text or "").strip()[:200]
        data["env_file_present"] = env_present
        data["env_secrets_redacted"] = True
        return data

    @staticmethod
    def _redact_secrets(obj: Any) -> Any:
        if isinstance(obj, dict):
            result: Dict[str, Any] = {}
            for k, v in obj.items():
                if isinstance(k, str) and SECRET_KEY_RE.search(k):
                    # Never expose the name or value of a secret-like key.
                    result["<redacted>"] = "<redacted>"
                else:
                    result[k] = HermesAdapter._redact_secrets(v)
            return result
        if isinstance(obj, list):
            return [HermesAdapter._redact_secrets(v) for v in obj]
        if isinstance(obj, str):
            return SECRET_VALUE_RE.sub("<redacted>", obj)
        return obj

    # ------------------------------------------------------------------ write
    def write(self, data: Dict[str, Any], approve: bool = False) -> bool:
        if not self._require_approval(f"write config ({self.config_file})", approve):
            return False
        if not _YAML:
            ui.error("PyYAML is required to write Hermes YAML config.")
            return False
        if not self.detect():
            ui.error("Hermes Everbloom profile not detected; cannot write.")
            return False

        # Back up before modifying.
        if not self.dry_run:
            self.backup.create_backup([self.config_file, self.profile_file], label="hermes-write")

        updated = False
        if "config" in data and isinstance(data["config"], dict):
            cfg = {}
            if self.config_file.exists():
                try:
                    cfg = yaml.safe_load(self.config_file.read_text(encoding="utf-8")) or {}
                except Exception:
                    cfg = {}
            cfg.update(data["config"])
            self.config_file.write_text(
                yaml.safe_dump(cfg, sort_keys=True) + "\n", encoding="utf-8"
            )
            updated = True
        if "profile_description" in data:
            self.profile_file.write_text(data["profile_description"] + "\n", encoding="utf-8")
            updated = True

        if updated:
            ui.success(f"Hermes config updated ({self.config_file})")
        return True

    # ------------------------------------------------------------------ theme
    def apply_theme(self, theme_name: str = "everbloom", approve: bool = False) -> bool:
        if not self._require_approval(f"apply theme '{theme_name}' to Hermes dashboard", approve):
            return False
        if not self.detect():
            ui.error("Hermes profile not detected; cannot apply theme.")
            return False
        if not self.dry_run and not _YAML:
            ui.error("PyYAML required to set Hermes dashboard theme.")
            return False

        data = {"config": {"dashboard": {"theme": theme_name}}}
        return self.write(data, approve=True)

    # ------------------------------------------------------------------ validate
    def validate(self) -> List[str]:
        problems: List[str] = []
        if not self.detect():
            problems.append("Hermes Everbloom profile directory not found")
            return problems
        if not CONFIG_FILE.exists():
            problems.append("Hermes config.yaml missing")
        if not _YAML:
            problems.append("PyYAML not installed; cannot validate Hermes YAML")
        return problems


__all__ = ["HermesAdapter", "HERMES_ROOT", "EVERBLOOM_PROFILE", "CONFIG_FILE", "PROFILE_FILE"]
