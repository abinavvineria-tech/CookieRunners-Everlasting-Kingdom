"""Everbloom visual identity layer for Oh My CookieRunners.

Provides a consistent terminal look-and-feel across the OMCR CLI:

  * Royal Blue  #4169E1
  * Gold        #FFD700
  * White       #FFFFFF
  * Cherry      #FF69B4 (cherry-blossom accent)

Works with Rich when available, otherwise falls back to plain ANSI escapes
so the interface never depends on optional packages.
"""

from __future__ import annotations

import contextlib
import sys
from typing import Iterable, Optional

try:  # Optional: Rich for beautiful typography.
    from rich.console import Console as _RichConsole
    from rich.panel import Panel as _RichPanel
    from rich.table import Table as _RichTable
    from rich.text import Text as _RichText

    _RICH = True
except Exception:  # pragma: no cover - Rich is optional.
    _RICH = False

# ---------------------------------------------------------------------------
# Everbloom palette
# ---------------------------------------------------------------------------
ROYAL_BLUE = "\x1b[38;2;65;105;225m"    # #4169E1
GOLD = "\x1b[38;2;255;215;0m"            # #FFD700
WHITE = "\x1b[38;2;255;255;255m"         # #FFFFFF
CHERRY = "\x1b[38;2;255;105;180m"        # #FF69B4
RESET = "\x1b[0m"
BOLD = "\x1b[1m"
DIM = "\x1b[2m"

PALETTE = {
    "royal_blue": ROYAL_BLUE,
    "gold": GOLD,
    "white": WHITE,
    "cherry": CHERRY,
    "reset": RESET,
    "bold": BOLD,
    "dim": DIM,
}

MOTTO = "One Run. One Dream. One United."
DEFAULT_PROFILE = "everbloom"


def _ansi(text: str, color: str) -> str:
    return f"{color}{text}{RESET}"


def _rich_console():
    if _RICH:
        return _RichConsole()
    return None


# ---------------------------------------------------------------------------
# Rich-backed helpers (used when Rich is available)
# ---------------------------------------------------------------------------
class _RichUI:
    def __init__(self) -> None:
        self.console = _RichConsole()

    # Rich-compatible color strings (Rich does not know "royal_blue"/"gold"/"cherry").
    RB = "#4169E1"   # royal blue
    GD = "#FFD700"   # gold
    CH = "#FF69B4"   # cherry

    def header(self, title: str, subtitle: Optional[str] = None) -> None:
        self.console.print()
        rule_text = _RichText(f"🌸  {title}", style=f"bold {self.RB}")
        self.console.print(rule_text, justify="left")
        if subtitle:
            self.console.print(_RichText(f"   {subtitle}", style="dim white"), justify="left")
        self.console.print(_RichText(MOTTO, style=f"bold {self.GD}"), justify="left")
        self.console.print()

    def panel(self, content: str, title: Optional[str] = None, style: str = "royal_blue") -> None:
        rich_style = {"royal_blue": self.RB, "gold": self.GD, "cherry": self.CH, "white": "white"}.get(style, self.RB)
        self.console.print(
            _RichPanel(content, title=title, border_style=rich_style, padding=(1, 2))
        )

    def success(self, message: str) -> None:
        self.console.print(_RichText("✅  " + message, style="bold green"))

    def error(self, message: str) -> None:
        self.console.print(_RichText("❌  " + message, style="bold red"))

    def warn(self, message: str) -> None:
        self.console.print(_RichText("⚠️  " + message, style="bold yellow"))

    def info(self, message: str) -> None:
        self.console.print(_RichText("ℹ️  " + message, style="white"))

    def table(self, headers: Iterable[str], rows: Iterable[Iterable[str]], title: Optional[str] = None) -> None:
        table = _RichTable(title=title, border_style=self.RB, header_style=f"bold {self.GD}")
        for h in headers:
            table.add_column(h, style="white", no_wrap=False)
        for row in rows:
            table.add_row(*[str(c) for c in row])
        self.console.print(table)

    def confirm(self, message: str, default: bool = False) -> bool:
        suffix = " [Y/n]" if default else " [y/N]"
        self.console.print(_RichText(f"❓  {message}{suffix} ", style=f"bold {self.CH}"), end="")
        answer = self.console.input("").strip().lower()
        if answer == "":
            return default
        return answer in ("y", "yes")

    def prompt(self, message: str, default: Optional[str] = None, secret: bool = False) -> str:
        suffix = f" [{default}]" if default is not None else ""
        self.console.print(_RichText(f"📝  {message}{suffix}: ", style=f"bold {self.CH}"), end="")
        if secret:
            import getpass

            return getpass.getpass("").strip()
        answer = self.console.input("").strip()
        return answer if answer else (default or "")

    @contextlib.contextmanager
    def status(self, message: str):
        with self.console.status(_RichText(message, style=f"bold {self.RB}"), spinner="bouncingBall"):
            yield

    def rule(self, title: Optional[str] = None) -> None:
        self.console.rule(_RichText(title or "", style=f"bold {self.RB}"))


# ---------------------------------------------------------------------------
# ANSI fallback helpers (no optional dependencies)
# ---------------------------------------------------------------------------
class _AnsiUI:
    def header(self, title: str, subtitle: Optional[str] = None) -> None:
        print()
        print(f"{BOLD}{ROYAL_BLUE}🌸  {title}{RESET}")
        if subtitle:
            print(f"{DIM}{WHITE}   {subtitle}{RESET}")
        print(f"{BOLD}{GOLD}{MOTTO}{RESET}")
        print()

    def panel(self, content: str, title: Optional[str] = None, style: str = "royal_blue") -> None:
        color = {"royal_blue": ROYAL_BLUE, "gold": GOLD, "cherry": CHERRY, "white": WHITE}.get(style, ROYAL_BLUE)
        lines = content.split("\n")
        width = max([len(t) for t in ([title or ""] + lines)] or [0]) + 4
        top = f"{color}┌{'─' * width}┐{RESET}"
        bot = f"{color}└{'─' * width}┘{RESET}"
        print(top)
        if title:
            print(f"{color}│{RESET} {BOLD}{WHITE}{title}{RESET} {' ' * (width - len(title) - 3)}{color}│{RESET}")
            print(f"{color}├{'─' * width}┤{RESET}")
        for line in lines:
            print(f"{color}│{RESET} {line}{' ' * (width - len(line) - 3)}{color}│{RESET}")
        print(bot)

    def success(self, message: str) -> None:
        print(f"\x1b[32m✅  {message}{RESET}")

    def error(self, message: str) -> None:
        print(f"\x1b[31m❌  {message}{RESET}", file=sys.stderr)

    def warn(self, message: str) -> None:
        print(f"\x1b[33m⚠️  {message}{RESET}")

    def info(self, message: str) -> None:
        print(f"\x1b[37mℹ️  {message}{RESET}")

    def table(self, headers, rows, title=None) -> None:
        cols = [str(h) for h in headers]
        widths = [len(c) for c in cols]
        data = [[str(c) for c in row] for row in rows]
        for row in data:
            for i, cell in enumerate(row):
                widths[i] = max(widths[i], len(cell))
        print()
        if title:
            print(f"{BOLD}{ROYAL_BLUE}{title}{RESET}")
        sep = "+".join("-" * (w + 2) for w in widths)
        print(f"{ROYAL_BLUE}+{sep}+{RESET}")
        print(
            f"{ROYAL_BLUE}|{RESET} "
            + f" {ROYAL_BLUE}|{RESET} ".join(f"{BOLD}{GOLD}{c}{RESET}{' ' * (w - len(c))}" for c, w in zip(cols, widths))
            + f" {ROYAL_BLUE}|{RESET}"
        )
        print(f"{ROYAL_BLUE}+{sep}+{RESET}")
        for row in data:
            print(
                f"{ROYAL_BLUE}|{RESET} "
                + f" {ROYAL_BLUE}|{RESET} ".join(f"{WHITE}{c}{RESET}{' ' * (w - len(c))}" for c, w in zip(row, widths))
                + f" {ROYAL_BLUE}|{RESET}"
            )
        print(f"{ROYAL_BLUE}+{sep}+{RESET}")
        print()

    def confirm(self, message: str, default: bool = False) -> bool:
        suffix = " [Y/n]" if default else " [y/N]"
        print(f"{BOLD}{CHERRY}❓  {message}{suffix}: {RESET}", end="")
        try:
            answer = input().strip().lower()
        except EOFError:
            return default
        if answer == "":
            return default
        return answer in ("y", "yes")

    def prompt(self, message: str, default: Optional[str] = None, secret: bool = False) -> str:
        suffix = f" [{default}]" if default is not None else ""
        print(f"{BOLD}{CHERRY}📝  {message}{suffix}: {RESET}", end="")
        if secret:
            import getpass

            return getpass.getpass("").strip()
        try:
            answer = input().strip()
        except EOFError:
            return default or ""
        return answer if answer else (default or "")

    @contextlib.contextmanager
    def status(self, message: str):
        print(f"{DIM}{ROYAL_BLUE}⏳  {message}...{RESET}")
        yield
        print(f"{GOLD}✓  {message} done.{RESET}")

    def rule(self, title: Optional[str] = None) -> None:
        print(f"\n{BOLD}{ROYAL_BLUE}──────────────── {title or ''} ───────────────{RESET}\n")


# ---------------------------------------------------------------------------
# Public UI facade
# ---------------------------------------------------------------------------
class UI:
    """Single UI object used across OMCR. Rich when available, ANSI otherwise."""

    def __init__(self) -> None:
        self._impl = _RichUI() if _RICH else _AnsiUI()
        self.rich = _RICH

    # Delegate everything to the underlying implementation.
    def __getattr__(self, name: str):
        return getattr(self._impl, name)


ui = UI()
"""Module-level UI instance. Import `ui` from `core.ui` everywhere in OMCR."""

__all__ = [
    "ui",
    "UI",
    "ROYAL_BLUE",
    "GOLD",
    "WHITE",
    "CHERRY",
    "RESET",
    "BOLD",
    "DIM",
    "PALETTE",
    "MOTTO",
    "DEFAULT_PROFILE",
]
