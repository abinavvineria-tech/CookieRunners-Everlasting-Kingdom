"""Base adapter for Oh My CookieRunners.

Every tool adapter derives from Adapter and implements detect/read/write/
apply_theme/validate. All writes are opt-in: they require explicit approval
and are always preceded by a backup. Secrets are redacted before display.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.backup_manager import BackupManager
from core.ui import ui

SECRET_KEY_RE = re.compile(r"(api.?key|secret|password|token|auth|private.?key)", re.IGNORECASE)
SECRET_VALUE_RE = re.compile(r"(nvapi-|sk-|gh[pousr]_-|AIza|xox[baprs]-)[A-Za-z0-9._-]{12,}")


def redact(text: str) -> str:
    """Redact likely secrets from text before display/logging."""
    result = text
    result = SECRET_VALUE_RE.sub("<redacted>", result)
    return result


class Adapter:
    name: str = "base"
    enabled: bool = True

    def __init__(self, backup: Optional[BackupManager] = None, dry_run: bool = False) -> None:
        self.backup = backup or BackupManager()
        self.dry_run = dry_run

    # ------------------------------------------------------------------ contract
    def detect(self) -> bool:
        """True if the target tool/config is present on this device."""
        raise NotImplementedError

    def read(self) -> Dict[str, Any]:
        """Read current configuration (secrets redacted)."""
        raise NotImplementedError

    def write(self, data: Dict[str, Any], approve: bool = False) -> bool:
        """Write configuration. Requires approval unless dry_run."""
        raise NotImplementedError

    def apply_theme(self, theme_name: str = "everbloom", approve: bool = False) -> bool:
        """Apply the Everbloom theme to this tool. Requires approval."""
        raise NotImplementedError

    def validate(self) -> List[str]:
        """Return validation problems (empty = valid)."""
        raise NotImplementedError

    # ------------------------------------------------------------------ helpers
    def _require_approval(self, action: str, approve: bool = False) -> bool:
        if self.dry_run:
            ui.info(f"[dry-run] would {action} on {self.name}")
            return True
        if not approve:
            ui.error(f"{self.name}: {action} requires explicit approval (--approve).")
            return False
        return True

    def _safe_read_text(self, path: Path) -> Optional[str]:
        if not path.exists():
            return None
        try:
            return path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            ui.warn(f"Could not read {path}: {exc}")
            return None


__all__ = ["Adapter", "redact"]
