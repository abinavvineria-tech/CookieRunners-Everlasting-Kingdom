"""Application entry point shared by the console script and ``python -m``."""

from __future__ import annotations

import sys

from everbloom_ssh.cli import main


def run(argv: list[str] | None = None) -> int:
    return main(argv)


if __name__ == "__main__":
    raise SystemExit(run())
