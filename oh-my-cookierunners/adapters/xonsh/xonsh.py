"""Xonsh adapter for Oh My CookieRunners.

Appends an Everbloom configuration block to ~/.xonshrc. Never overwrites
the user's existing .xonshrc; additions require approval and are backed up.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from adapters.base import Adapter
from core.backup_manager import BackupManager
from core.ui import ui

XONSHRC = Path.home() / ".xonshrc"
EVERBLOOM_BLOCK_MARKER = "# --- OMCR Everbloom block ---"


XONSH_BLOCK = '''
# --- OMCR Everbloom block ---
# Added by Oh My CookieRunners (omcr). Royal Blue / Gold / White theme.
import os
import builtins
_xsh = builtins.__xonsh__

EVERBLOOM_ROYAL_BLUE = '\\x1b[38;2;65;105;225m'
EVERBLOOM_GOLD       = '\\x1b[38;2;255;215;0m'
EVERBLOOM_WHITE      = '\\x1b[38;2;255;255;255m'
EVERBLOOM_RESET      = '\\x1b[0m'

def _omcr_everbloom_prompt():
    cwd = os.getcwd()
    home = os.path.expanduser('~')
    display = '~' if cwd == home else (cwd[len(home):] if cwd.startswith(home + os.sep) else cwd)
    return (f'{EVERBLOOM_ROYAL_BLUE}🌸 Everbloom {EVERBLOOM_WHITE}{display}'
            f'{EVERBLOOM_RESET}\\n{EVERBLOOM_GOLD}╰─❯ {EVERBLOOM_RESET}')

_xsh.env['PROMPT'] = _omcr_everbloom_prompt
# --- end OMCR Everbloom block ---
'''


class XonshAdapter(Adapter):
    name = "xonsh"

    def __init__(self, backup: Optional[BackupManager] = None, dry_run: bool = False) -> None:
        super().__init__(backup=backup, dry_run=dry_run)

    def detect(self) -> bool:
        return XONSHRC.exists()

    def read(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {"detected": self.detect(), "has_omcr_block": False}
        if not self.detect():
            return data
        text = self._safe_read_text(XONSHRC) or ""
        data["has_omcr_block"] = EVERBLOOM_BLOCK_MARKER in text
        data["size_bytes"] = len(text.encode("utf-8"))
        return data

    def write(self, data: Dict[str, Any], approve: bool = False) -> bool:
        if not self._require_approval(f"append Everbloom block to {XONSHRC}", approve):
            return False
        if not self.detect():
            ui.error(".xonshrc not detected; cannot append.")
            return False
        if not self.dry_run:
            self.backup.create_backup([XONSHRC], label="xonsh-append")
        text = XONSHRC.read_text(encoding="utf-8")
        if EVERBLOOM_BLOCK_MARKER in text:
            ui.info("OMCR Everbloom block already present in .xonshrc.")
            return True
        new_text = text.rstrip() + "\n" + XONSH_BLOCK
        XONSHRC.write_text(new_text, encoding="utf-8")
        ui.success(f"Appended Everbloom block to {XONSHRC}")
        return True

    def apply_theme(self, theme_name: str = "everbloom", approve: bool = False) -> bool:
        return self.write({}, approve=approve)

    def validate(self) -> List[str]:
        problems: List[str] = []
        if not self.detect():
            problems.append(".xonshrc not found")
        return problems


__all__ = ["XonshAdapter", "XONSHRC"]
