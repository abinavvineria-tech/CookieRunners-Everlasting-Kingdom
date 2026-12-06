"""Tests for the terminal interface layer (Gum integration and fallbacks).

These tests cover the plain-text fallbacks and the detection helpers. The
live Gum behaviour requires a pseudo-terminal and is exercised by
``tests/verify_gum_tui.py``.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from everbloom_firewall.theme import Theme  # noqa: E402
from everbloom_firewall.ui import (  # noqa: E402
    UI,
    _temp_root,
    dev_tty_available,
    gum_usable,
    stdin_is_tty,
    strip_ansi,
    tty_available,
)


class TestAnsiStripping(unittest.TestCase):
    def test_removes_colour_sequences(self) -> None:
        self.assertEqual(strip_ansi("\x1b[38;5;226mGOLD\x1b[0m"), "GOLD")

    def test_removes_cursor_sequences(self) -> None:
        self.assertEqual(strip_ansi("\x1b[2J\x1b[Htext"), "text")

    def test_removes_private_parameter_sequences(self) -> None:
        # bubbletea emits these; they must not leak into captured values.
        self.assertEqual(strip_ansi("\x1b[>4m\x1b[<1uvalue"), "value")

    def test_removes_osc_sequences(self) -> None:
        self.assertEqual(strip_ansi("\x1b]11;?\x07value"), "value")

    def test_plain_text_unchanged(self) -> None:
        self.assertEqual(strip_ansi("plain value"), "plain value")


class TestTerminalDetection(unittest.TestCase):
    def test_helpers_return_bool(self) -> None:
        for helper in (tty_available, stdin_is_tty, dev_tty_available, gum_usable):
            self.assertIsInstance(helper(), bool)

    def test_temp_root_is_writable(self) -> None:
        root = Path(_temp_root())
        self.assertTrue(root.exists())
        probe = root / ".cruguard-write-probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()


class TestUiFallbacks(unittest.TestCase):
    """The UI must remain usable when no terminal is available."""

    def setUp(self) -> None:
        self.ui = UI(Theme(enabled=False), use_tui=False)

    def test_use_tui_disabled_when_requested(self) -> None:
        self.assertFalse(self.ui.use_tui)

    def test_table_renders_plain(self) -> None:
        rendered = self.ui.table(["A", "B"], [["1", "2"]])
        self.assertIn("A", rendered)
        self.assertIn("| 1 | 2 |", rendered)

    def test_table_handles_empty_rows(self) -> None:
        rendered = self.ui.table(["A"], [])
        self.assertIn("A", rendered)

    def test_table_handles_unicode(self) -> None:
        rendered = self.ui.table(["Service"], [["gitea ✓"]])
        self.assertIn("gitea ✓", rendered)

    def test_output_helpers_do_not_raise(self) -> None:
        self.ui.info("info")
        self.ui.ok("ok")
        self.ui.warn("warn")
        self.ui.fail("fail")
        self.ui.dim("dim")
        self.ui.dry("dry")

    def test_choose_fallback_reads_number(self) -> None:
        import io
        import builtins

        original = builtins.input
        builtins.input = lambda *_: "2"
        try:
            result = self.ui.choose("Pick", ["alpha", "beta"])
        finally:
            builtins.input = original
        self.assertEqual(result, "beta")

    def test_choose_fallback_returns_none_on_eof(self) -> None:
        import builtins

        original = builtins.input

        def raiser(*_):
            raise EOFError

        builtins.input = raiser
        try:
            result = self.ui.choose("Pick", ["alpha"])
        finally:
            builtins.input = original
        self.assertIsNone(result)

    def test_confirm_fallback_default_no(self) -> None:
        import builtins

        original = builtins.input
        builtins.input = lambda *_: ""
        try:
            self.assertFalse(self.ui.confirm("Sure?", default=False))
            self.assertTrue(self.ui.confirm("Sure?", default=True))
        finally:
            builtins.input = original

    def test_confirm_fallback_yes(self) -> None:
        import builtins

        original = builtins.input
        builtins.input = lambda *_: "y"
        try:
            self.assertTrue(self.ui.confirm("Sure?", default=False))
        finally:
            builtins.input = original

    def test_ask_fallback_returns_value(self) -> None:
        import builtins

        original = builtins.input
        builtins.input = lambda *_: "captain"
        try:
            self.assertEqual(self.ui.ask("Name", "placeholder"), "captain")
        finally:
            builtins.input = original

    def test_ask_fallback_uses_default(self) -> None:
        import builtins

        original = builtins.input
        builtins.input = lambda *_: ""
        try:
            self.assertEqual(self.ui.ask("Name", "placeholder", default="fallback"), "fallback")
        finally:
            builtins.input = original

    def test_choose_with_no_options_returns_none(self) -> None:
        self.assertIsNone(self.ui.choose("Pick", []))


if __name__ == "__main__":
    unittest.main(verbosity=2)
