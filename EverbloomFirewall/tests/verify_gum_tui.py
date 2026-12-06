"""Live Gum integration test — runs the real widgets inside a pseudo-terminal.

This test is skipped automatically when Gum or ``script(1)`` is unavailable,
or when the environment cannot provide a pseudo-terminal.

Run directly:  python3 tests/verify_gum_tui.py
"""

from __future__ import annotations

import fcntl
import os
import pty
import re
import select
import shutil
import struct
import subprocess
import sys
import termios
import time
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from everbloom_firewall.theme import Theme  # noqa: E402
from everbloom_firewall.ui import UI, gum_usable  # noqa: E402

ANSI = re.compile(
    r"\x1b\[[0-9;?<>=!]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[=>78MDEHc]"
)


def run_in_pty(code: str, feeds: list[bytes], wait: float = 18.0) -> tuple[str, int | None]:
    """Run ``code`` (python) in a sized pty, feeding keystrokes."""
    out_file = Path(os.environ.get("TMPDIR", "/tmp")) / "cruguard-pty-out.txt"
    pid, fd = pty.fork()
    if pid == 0:
        handle = os.open(str(out_file), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.dup2(handle, 1)
        os.execvpe(sys.executable, [sys.executable, "-c", code], os.environ.copy())
        os._exit(1)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 45, 110, 0, 0))
    deadline = time.time() + wait
    pending = list(feeds)
    next_feed = time.time() + 2.0
    code_rc = None
    while time.time() < deadline:
        ready, _, _ = select.select([fd], [], [], 0.3)
        if ready:
            try:
                os.read(fd, 4096)
            except OSError:
                pass
        if pending and time.time() >= next_feed:
            os.write(fd, pending.pop(0))
            next_feed = time.time() + 2.0
        try:
            done, status = os.waitpid(pid, os.WNOHANG)
            if done:
                code_rc = os.waitstatus_to_exitcode(status)
                break
        except ChildProcessError:
            break
    try:
        os.close(fd)
    except OSError:
        pass
    if code_rc is None:
        try:
            os.kill(pid, 9)
            os.waitpid(pid, 0)
        except (ProcessLookupError, ChildProcessError):
            pass
    text = out_file.read_text(encoding="utf-8", errors="replace") if out_file.exists() else ""
    out_file.unlink(missing_ok=True)
    return text, code_rc


def last_value(text: str) -> str:
    """Return the final meaningful line of a pty session."""
    lines = [ANSI.sub("", line).strip() for line in text.splitlines()]
    lines = [line for line in lines if line]
    return lines[-1] if lines else ""


PREAMBLE = (
    "import sys; sys.path.insert(0, %r)\n"
    "from everbloom_firewall.theme import Theme\n"
    "from everbloom_firewall.ui import UI\n"
    "ui = UI(Theme(enabled=False), use_tui=True)\n"
) % str(SRC)


@unittest.skipUnless(shutil.which("gum") and shutil.which("script"), "gum or script(1) missing")
class TestLiveGum(unittest.TestCase):
    """Exercise the real Gum widgets through a pseudo-terminal."""

    def test_choose_returns_first_option(self) -> None:
        text, _ = run_in_pty(
            PREAMBLE + "print('PICK:', ui.choose('Pick one', ['alpha','beta','gamma']))\n",
            [b"\r"],
        )
        self.assertIn("alpha", last_value(text))

    def test_choose_returns_second_option(self) -> None:
        text, _ = run_in_pty(
            PREAMBLE + "print('PICK:', ui.choose('Pick one', ['alpha','beta','gamma']))\n",
            [b"\x1b[B", b"\r"],
        )
        self.assertIn("beta", last_value(text))

    def test_confirm_yes(self) -> None:
        text, _ = run_in_pty(
            PREAMBLE + "print('CONFIRM:', ui.confirm('Sure?', default=False))\n",
            [b"y", b"\r"],
        )
        self.assertIn("True", last_value(text))

    def test_confirm_no(self) -> None:
        text, _ = run_in_pty(
            PREAMBLE + "print('CONFIRM:', ui.confirm('Sure?', default=True))\n",
            [b"n", b"\r"],
        )
        self.assertIn("False", last_value(text))

    def test_confirm_default_is_no(self) -> None:
        text, _ = run_in_pty(
            PREAMBLE + "print('CONFIRM:', ui.confirm('Sure?', default=False))\n",
            [b"\r"],
        )
        self.assertIn("False", last_value(text))

    def test_input_returns_typed_value(self) -> None:
        text, _ = run_in_pty(
            PREAMBLE + "print('ASK:', ui.ask('Name', 'placeholder'))\n",
            [b"captain", b"\r"],
        )
        self.assertIn("captain", last_value(text))

    def test_table_renders_rows(self) -> None:
        text, _ = run_in_pty(
            PREAMBLE + "print(ui.table(['A','B'], [['1','2'],['3','4']]))\n",
            [],
        )
        plain = ANSI.sub("", text)
        self.assertIn("1", plain)
        self.assertIn("4", plain)


if __name__ == "__main__":
    unittest.main(verbosity=2)
