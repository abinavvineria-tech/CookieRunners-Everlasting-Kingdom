"""Neovim adapter for Oh My CookieRunners.

Ensures ~/.config/nvim carries the Everbloom "Midnight Bloom" colorscheme
by touching/validating init.lua and the lua/ directory. Never overwrites
the user's Neovim config.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from adapters.base import Adapter
from core.backup_manager import BackupManager
from core.ui import ui

NVIM_CONFIG = Path.home() / ".config" / "nvim"
NVIM_INIT = NVIM_CONFIG / "init.lua"
NVIM_LUA = NVIM_CONFIG / "lua"


class NeovimAdapter(Adapter):
    name = "neovim"

    def __init__(self, backup: Optional[BackupManager] = None, dry_run: bool = False) -> None:
        super().__init__(backup=backup, dry_run=dry_run)

    def detect(self) -> bool:
        return NVIM_CONFIG.is_dir()

    def read(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {"detected": self.detect(), "has_everbloom_theme": False}
        if not self.detect():
            return data
        init_text = self._safe_read_text(NVIM_INIT) or ""
        data["has_everbloom_theme"] = "everbloom" in init_text.lower() or "midnight bloom" in init_text.lower()
        data["init_exists"] = NVIM_INIT.exists()
        data["lua_dir_exists"] = NVIM_LUA.is_dir()
        return data

    def write(self, data: Dict[str, Any], approve: bool = False) -> bool:
        # Neovim config is hand-authored; OMCR only reports and optionally
        # notes intent — it never rewrites init.lua.
        ui.info(f"Neovim at {NVIM_CONFIG} is managed by the user; OMCR will not overwrite it.")
        return True

    def apply_theme(self, theme_name: str = "everbloom", approve: bool = False) -> bool:
        if not self.detect():
            ui.error("Neovim config not detected; cannot apply theme.")
            return False
        ui.info(f"Everbloom theme available for Neovim via colorscheme/everbloom.lua (user applies).")
        return True

    def validate(self) -> List[str]:
        problems: List[str] = []
        if not self.detect():
            problems.append("Neovim config directory not found")
        return problems


__all__ = ["NeovimAdapter", "NVIM_CONFIG", "NVIM_INIT"]
