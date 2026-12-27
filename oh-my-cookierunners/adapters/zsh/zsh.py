"""Zsh adapter for Oh My CookieRunners.

Creates ~/.zshrc with an Everbloom prompt when zsh is available. Never
overwrites an existing .zshrc without approval.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from adapters.base import Adapter
from core.backup_manager import BackupManager
from core.ui import ui

ZSHRC = Path.home() / ".zshrc"

ZSH_BLOCK = '''
# --- OMCR Everbloom block ---
# Added by Oh My CookieRunners (omcr). Royal Blue / Gold / White theme.
autoload -U colors && colors
EVERBLOOM_ROYAL_BLUE="%F{blue}"
EVERBLOOM_GOLD="%F{yellow}"
EVERBLOOM_WHITE="%F{white}"
EVERBLOOM_RESET="%f"
PROMPT='${EVERBLOOM_ROYAL_BLUE}🌸 Everbloom ${EVERBLOOM_WHITE}%~${EVERBLOOM_RESET}
${EVERBLOOM_GOLD}╰─❯ ${EVERBLOOM_RESET}'
# --- end OMCR Everbloom block ---
'''


class ZshAdapter(Adapter):
    name = "zsh"

    def __init__(self, backup: Optional[BackupManager] = None, dry_run: bool = False) -> None:
        super().__init__(backup=backup, dry_run=dry_run)

    def detect(self) -> bool:
        """zsh is an optional adapter; 'detected' means zsh is installed or a .zshrc exists."""
        import shutil

        return shutil.which("zsh") is not None or ZSHRC.exists()

    def read(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {"detected": self.detect(), "has_omcr_block": False}
        if not self.detect():
            return data
        text = self._safe_read_text(ZSHRC) or ""
        data["has_omcr_block"] = "OMCR Everbloom block" in text
        data["size_bytes"] = len(text.encode("utf-8"))
        return data

    def write(self, data: Dict[str, Any], approve: bool = False) -> bool:
        if not self._require_approval(f"create/write {ZSHRC}", approve):
            return False
        if not self.dry_run:
            self.backup.create_backup([ZSHRC], label="zsh-write") if ZSHRC.exists() else None
        if ZSHRC.exists() and "OMCR Everbloom block" in ZSHRC.read_text(encoding="utf-8"):
            ui.info("OMCR Everbloom block already present in .zshrc.")
            return True
        new_text = (ZSHRC.read_text(encoding="utf-8") if ZSHRC.exists() else "").rstrip() + "\n" + ZSH_BLOCK
        ZSHRC.write_text(new_text, encoding="utf-8")
        ui.success(f"Wrote Everbloom block to {ZSHRC}")
        return True

    def apply_theme(self, theme_name: str = "everbloom", approve: bool = False) -> bool:
        return self.write({}, approve=approve)

    def validate(self) -> List[str]:
        problems: List[str] = []
        if not self.detect():
            problems.append(".zshrc not found (zsh adapter optional)")
        return problems


__all__ = ["ZshAdapter", "ZSHRC"]
