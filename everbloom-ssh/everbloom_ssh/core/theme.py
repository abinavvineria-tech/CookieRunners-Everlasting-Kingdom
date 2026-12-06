"""White Lily design system for Everbloom SSH.

One palette drives the CLI (ANSI), the Textual TUI and the PySide6 GUI
so the visual identity is consistent across platforms.
"""

from __future__ import annotations

# --- White Lily palette -------------------------------------------------
PEARL_WHITE = "#F8F7F0"
LILY_WHITE = "#FFFFFF"
ROYAL_GOLD = "#D8BD78"
SOFT_GREEN = "#A8C5A0"
BOTANICAL_GREEN = "#536D55"
MIDNIGHT = "#182332"

PALETTE: dict[str, str] = {
    "pearl_white": PEARL_WHITE,
    "lily_white": LILY_WHITE,
    "royal_gold": ROYAL_GOLD,
    "soft_green": SOFT_GREEN,
    "botanical_green": BOTANICAL_GREEN,
    "midnight": MIDNIGHT,
}

# --- ANSI codes for plain-terminal CLI rendering ------------------------
class Ansi:
    """Minimal ANSI styling helpers (no dependency)."""

    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    # 24-bit colours from the White Lily palette.
    GOLD = "\033[38;2;216;189;120m"
    SOFT_GREEN = "\033[38;2;168;197;160m"
    BOTANICAL = "\033[38;2;83;109;85m"
    PEARL = "\033[38;2;248;247;240m"
    WHITE = "\033[37m"
    RED = "\033[31m"
    GREEN = "\033[32m"

    @classmethod
    def gold(cls, text: str) -> str:
        return f"{cls.BOLD}{cls.GOLD}{text}{cls.RESET}"

    @classmethod
    def green(cls, text: str) -> str:
        return f"{cls.SOFT_GREEN}{text}{cls.RESET}"

    @classmethod
    def error(cls, text: str) -> str:
        return f"{cls.BOLD}{cls.RED}{text}{cls.RESET}"

    @classmethod
    def dim(cls, text: str) -> str:
        return f"{cls.DIM}{text}{cls.RESET}"


def use_color() -> bool:
    """Return True when colour output is appropriate for stdout."""
    import os
    import sys

    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("EVERBLOOM_SSH_NO_COLOR"):
        return False
    return bool(sys.stdout.isatty())


def banner() -> str:
    """Textual/CLI banner block (plain text, palette applied by caller)."""
    from everbloom_ssh import APP_NAME, EDITION, MOTTO

    lines = [
        "  _   _           _            ____ ____  _   _    ",
        " | \\ | | ___ _   | |__   ___  / ___/ ___|| | | |   ",
        " |  \\| |/ _ \\ \\ / / _ \\ / _ \\ \\___ \\___ \\| |_| |   ",
        " | |\\  |  __/\\ V / |_) | (_) | ___) | ___) |  _  |   ",
        " |_| \\_|\\___| \\_/|_.__/ \\___/ |____/|____/|_| |_|   ",
        "",
        f"  {APP_NAME} — {EDITION} Edition  🌸",
        "  One Connection. One Kingdom. One United.",
        f"  {MOTTO}",
    ]
    return "\n".join(lines)
