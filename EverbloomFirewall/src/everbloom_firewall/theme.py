"""Everbloom visual theme — Royal Blue, Gold and White.

Provides the shared colour palette, ASCII artwork and status indicators
used by every CRU Guard surface (CLI output and Gum menus).
"""

from __future__ import annotations

import os
import shutil
import sys

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
BLUE = "\033[38;5;63m"     # Royal Blue
GOLD = "\033[38;5;226m"    # Everbloom Gold
WHITE = "\033[38;5;255m"   # Lily White
GREEN = "\033[38;5;46m"    # Botanical Green
AMBER = "\033[38;5;214m"
RED = "\033[38;5;196m"
DIM = "\033[38;5;244m"
BOLD = "\033[1m"
RESET = "\033[0m"

# ---------------------------------------------------------------------------
# Identity
# ---------------------------------------------------------------------------
APP_NAME = "Everbloom Firewall"
ENGINE_NAME = "CRU Guard"
ORGANIZATION = "Cookie Runners United"
MOTTO = "One Run. One Dream. One Secure Kingdom."
PLATFORM = "Native Termux (Android, ARM64)"

FLOWER_ART = r"""
        .-.
       (   )
        \_/
      .=======.
     /  .---.  \
    |  ( E V )  |
     \  '---'  /
      '======='
"""

SHIELD_ART = r"""
      /^^^^^^^^^^^^^^^\
     /  CRU  GUARD    \
    |   .=========.   |
    |   |  SECURE |   |
    |   '========='   |
     \   .--------.  /
      \  '--------' /
       \^^^^^^^^^^^^/
"""


def colors_enabled(stream=None) -> bool:
    """Return True when ANSI colour should be emitted."""
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("EVERBLOOM_FORCE_COLOR"):
        return True
    stream = stream if stream is not None else sys.stdout
    try:
        return bool(stream.isatty())
    except Exception:
        return False


class Theme:
    """Tiny colour helper that degrades to plain text when disabled."""

    def __init__(self, enabled: bool | None = None):
        self.enabled = colors_enabled() if enabled is None else bool(enabled)

    # -- core ---------------------------------------------------------------
    def paint(self, text: str, color: str = "", bold: bool = False) -> str:
        if not self.enabled or not color:
            return text
        prefix = BOLD if bold else ""
        return f"{prefix}{color}{text}{RESET}"

    def blue(self, text: str, bold: bool = False) -> str:
        return self.paint(text, BLUE, bold)

    def gold(self, text: str, bold: bool = False) -> str:
        return self.paint(text, GOLD, bold)

    def white(self, text: str, bold: bool = False) -> str:
        return self.paint(text, WHITE, bold)

    def green(self, text: str, bold: bool = False) -> str:
        return self.paint(text, GREEN, bold)

    def amber(self, text: str, bold: bool = False) -> str:
        return self.paint(text, AMBER, bold)

    def red(self, text: str, bold: bool = False) -> str:
        return self.paint(text, RED, bold)

    def dim(self, text: str, bold: bool = False) -> str:
        return self.paint(text, DIM, bold)

    # -- indicators ---------------------------------------------------------
    def ok(self, text: str) -> str:
        return self.green("[ OK ]") + " " + text

    def warn(self, text: str) -> str:
        return self.amber("[WARN]") + " " + text

    def fail(self, text: str) -> str:
        return self.red("[FAIL]") + " " + text

    def info(self, text: str) -> str:
        return self.blue("[INFO]") + " " + text

    def deny(self, text: str) -> str:
        return self.red("[DENY]") + " " + text

    def locked(self, text: str) -> str:
        return self.gold("[LOCK]") + " " + text

    # -- art ----------------------------------------------------------------
    def banner(self, show_art: bool = True) -> str:
        lines = [
            self.blue("=" * 58, bold=True),
            self.gold(f"  {APP_NAME}  —  {ENGINE_NAME}", bold=True),
            self.white(f"  {ORGANIZATION}"),
            self.dim(f"  {MOTTO}"),
            self.blue("=" * 58, bold=True),
        ]
        if show_art:
            art = []
            for line in (FLOWER_ART + SHIELD_ART).splitlines():
                art.append(self.gold(line) if line.strip() else line)
            lines.extend(art)
            lines.append(self.dim(f"  {PLATFORM}"))
            lines.append(self.blue("=" * 58, bold=True))
        return "\n".join(lines)

    def rule_line(self, width: int = 58) -> str:
        return self.blue("-" * width)


def gum_binary() -> str | None:
    """Return the path to the Gum binary if it is installed."""
    return shutil.which("gum")


def script_binary() -> str | None:
    """Return the path to ``script(1)`` if it is available."""
    return shutil.which("script")
