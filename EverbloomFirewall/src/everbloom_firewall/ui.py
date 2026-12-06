"""Everbloom terminal interface: Gum menus plus a plain-text fallback.

Gum's interactive widgets need a real terminal. Two constraints shape this
module:

* Gum renders its interface on ``/dev/tty`` and reports the answer on
  stdout, so stdout must stay a terminal — piping Gum's output makes
  widgets such as ``input`` fail outright.
* CRU Guard itself must capture the answer, which means Gum cannot simply
  inherit stdout.

The resolution is to run each interactive widget under ``script(1)``, which
allocates a pseudo-terminal for Gum. Gum then sees a genuine TTY while
CRU Guard keeps control of the real stdout.

When no terminal is available (pipes, CI, ``cruguard --no-tui``) every menu
falls back to a numbered plain-text prompt, so the CLI never deadlocks and
stays scriptable.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Sequence

from .theme import Theme, gum_binary, script_binary

_ANSI_RE = re.compile(
    r"\x1b\[[0-9;?<>=!]*[ -/]*[@-~]"  # CSI sequences (colours, cursor moves)
    r"|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)"  # OSC sequences (titles, colours)
    r"|\x1b[=>78MDEHc]"  # other single-character escapes
)


def tty_available() -> bool:
    """True when stdout is attached to a terminal (for colours and clearing)."""
    try:
        return bool(sys.stdout.isatty())
    except Exception:
        return False


def stdin_is_tty() -> bool:
    """True when stdin is attached to a terminal (needed for keyboard input)."""
    try:
        return bool(sys.stdin.isatty())
    except Exception:
        return False


def dev_tty_available() -> bool:
    """True when ``/dev/tty`` can be opened.

    Gum's widgets render their interface on ``/dev/tty`` rather than on
    stdout, so this is what actually decides whether the TUI can appear.
    """
    try:
        with open("/dev/tty", "r"):
            return True
    except OSError:
        return False


def gum_usable() -> bool:
    """True when Gum is installed *and* the terminal can drive it."""
    if not gum_binary():
        return False
    if not (stdin_is_tty() and dev_tty_available()):
        return False
    # ``script`` is what gives Gum a usable TTY while we capture its answer.
    return script_binary() is not None


def strip_ansi(text: str) -> str:
    """Remove ANSI escape sequences from a string."""
    return _ANSI_RE.sub("", text).strip()


def _temp_root() -> str:
    """Return a writable directory for temporary files.

    Android's ``/tmp`` is read-only inside Termux, so ``TMPDIR`` is used
    when it is set.
    """
    return os.environ.get("TMPDIR") or tempfile.gettempdir()


class UI:
    """Interactive helpers shared by every CRU Guard command."""

    def __init__(self, theme: Theme, use_tui: bool = True, dry_run: bool = False):
        self.theme = theme
        self.use_tui = use_tui and gum_usable()
        self.dry_run = dry_run
        self._gum = gum_binary()
        self._script = script_binary()

    # -- output -------------------------------------------------------------
    def print(self, text: str = "") -> None:
        print(text)

    def info(self, text: str) -> None:
        print(self.theme.info(text))

    def ok(self, text: str) -> None:
        print(self.theme.ok(text))

    def warn(self, text: str) -> None:
        print(self.theme.warn(text))

    def dim(self, text: str) -> None:
        print(self.theme.dim(text))

    def fail(self, text: str) -> None:
        print(self.theme.red(text))

    def dry(self, text: str) -> None:
        print(self.theme.gold("[DRY ]") + " " + text)

    def banner(self) -> None:
        print(self.theme.banner())

    # -- gum primitives -----------------------------------------------------
    def _gum_exec(
        self,
        args: Sequence[str],
        stdin_data: str | None = None,
        timeout: int = 60,
    ) -> tuple[str, int]:
        """Run a static Gum widget with piped input.

        ``gum table --print`` reads its *data* from stdin and writes the
        result to stdout. It renders no interactive interface, so it needs
        no terminal of its own.
        """
        if not self._gum:
            return "", -1
        try:
            result = subprocess.run(
                [self._gum, *args],
                input=stdin_data if stdin_data is not None else "",
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return "", -1
        return (result.stdout or "").strip(), result.returncode

    def _gum_tty_exec(
        self,
        args: Sequence[str],
        stdin_data: str | None = None,
        timeout: int = 60,
    ) -> tuple[str, int]:
        """Run an interactive Gum widget under a pseudo-terminal.

        Gum renders its interface on the terminal and reports the answer on
        stdout. CRU Guard must capture that answer without hiding the
        interface, so the widget is wrapped in ``script(1)``:

            script -qec "gum ... < options > result" /dev/null

        ``script`` owns a real pty (which Gum renders onto and reads
        keystrokes from) while the shell redirection captures Gum's answer
        into a file that this function reads back.
        """
        if not self._gum or not self._script:
            return "", -1

        workdir = Path(tempfile.mkdtemp(prefix="cruguard-gum-", dir=_temp_root()))
        try:
            options_file = workdir / "options"
            result_file = workdir / "result"
            if stdin_data is not None:
                options_file.write_text(stdin_data, encoding="utf-8")

            parts = [_shell_quote(self._gum), *(_shell_quote(part) for part in args)]
            if stdin_data is not None:
                parts.append(f"< {_shell_quote(str(options_file))}")
            parts.append(f"> {_shell_quote(str(result_file))}")
            command = " ".join(parts)

            # stdout is inherited so the interface stays visible to the user;
            # only Gum's own answer is redirected to a file.
            try:
                result = subprocess.run(
                    [self._script, "-qec", command, "/dev/null"],
                    stdin=None,
                    stdout=None,
                    stderr=subprocess.DEVNULL,
                    timeout=timeout,
                    check=False,
                )
            except (OSError, subprocess.SubprocessError):
                return "", -1

            answer = ""
            if result_file.exists():
                try:
                    answer = result_file.read_text(encoding="utf-8").strip()
                except OSError:
                    answer = ""
            return answer, result.returncode
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

    def _gum_value(self, args: Sequence[str], stdin_data: str | None = None) -> str:
        """Run a static Gum widget and return its plain-text output."""
        raw, _ = self._gum_exec(args, stdin_data=stdin_data)
        return strip_ansi(raw) if raw else ""

    def choose(self, header: str, options: Sequence[str], cursor: str = "❯") -> str | None:
        """Present a menu and return the chosen option (or None)."""
        if not options:
            return None
        if self.use_tui:
            styled_header = f"{self.theme.gold(header)}\n"
            choice, _ = self._gum_tty_exec(
                ["choose", "--header", styled_header, "--cursor", cursor],
                stdin_data="\n".join(options) + "\n",
            )
            if choice:
                return strip_ansi(choice)
            return None

        # Plain-text fallback.
        print(self.theme.gold(header))
        for index, option in enumerate(options, start=1):
            print(f"  {self.theme.blue(str(index))}) {option}")
        while True:
            try:
                raw = input(self.theme.blue("choice> ")).strip()
            except (EOFError, KeyboardInterrupt):
                print()
                return None
            if not raw:
                continue
            if raw.isdigit() and 1 <= int(raw) <= len(options):
                return options[int(raw) - 1]
            for option in options:
                if raw.lower() == option.lower():
                    return option
            print(self.theme.red(f"'{raw}' is not one of the options"))

    def confirm(self, question: str, default: bool = False) -> bool:
        """Ask a yes/no question.

        ``gum confirm`` signals its answer through the **exit code**
        (0 = yes, 1 = no), not through stdout.
        """
        if self.use_tui:
            args = ["confirm", question, "--default=yes" if default else "--default=no"]
            _, code = self._gum_tty_exec(args)
            if code == 0:
                return True
            if code == 1:
                return False
            return default
        suffix = "[Y/n]" if default else "[y/N]"
        try:
            raw = input(f"{self.theme.gold(question)} {self.theme.dim(suffix)} ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return False
        if not raw:
            return default
        return raw in ("y", "yes")

    def ask(self, question: str, placeholder: str = "", default: str = "") -> str | None:
        """Ask for a free-text value."""
        if self.use_tui:
            args = ["input", "--placeholder", placeholder or question]
            value, _ = self._gum_tty_exec(args)
            if value:
                return strip_ansi(value)
            return None
        hint = f" ({placeholder})" if placeholder else ""
        try:
            raw = input(f"{self.theme.gold(question)}{self.theme.dim(hint)} ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return None
        return raw if raw else default

    def table(self, headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
        """Render a table, using Gum when available.

        ``gum table`` is interactive by default; ``--print`` makes it emit a
        static table, which is what a report needs.
        """
        if self.use_tui:
            csv = ",".join(str(header) for header in headers)
            body = "\n".join(",".join(str(cell) for cell in row) for row in rows)
            rendered = self._gum_value(
                ["table", "--print", "--columns", csv, "--border", "rounded"],
                stdin_data=body + "\n",
            )
            if rendered:
                return rendered
        widths = [len(str(header)) for header in headers]
        for row in rows:
            for index, cell in enumerate(row):
                widths[index] = max(widths[index], len(str(cell)))
        separator = "+" + "+".join("-" * (width + 2) for width in widths) + "+"
        lines = [separator]
        lines.append("| " + " | ".join(str(h).ljust(widths[i]) for i, h in enumerate(headers)) + " |")
        lines.append(separator)
        for row in rows:
            lines.append("| " + " | ".join(str(cell).ljust(widths[i]) for i, cell in enumerate(row)) + " |")
        lines.append(separator)
        return "\n".join(lines)

    def spinner(self, message: str, work: Callable[[], Any]) -> Any:
        """Run ``work`` while showing a spinner (Gum) or a plain message."""
        print(self.theme.gold(f"⟳ {message}"))
        return work()


def _shell_quote(value: str) -> str:
    """Quote a value for safe use inside a shell command string."""
    import shlex

    return shlex.quote(value)


def _strip_ansi(text: str) -> str:
    """Remove ANSI escape sequences from a string."""
    return strip_ansi(text)


def clear_screen() -> None:
    """Clear the terminal when it is safe to do so."""
    if tty_available() and os.environ.get("TERM") not in (None, "", "dumb"):
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()
