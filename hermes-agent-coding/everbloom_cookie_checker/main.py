"""Entry point for the Everbloom Cookie Name Checker.

Run:
    python3 main.py
    python3 main.py "White Lily Cookie"
    python3 main.py --list
    python3 main.py --names "Pure Vanilla Cookie,Strawberry Cookie,Unknown Cookie"

By Captain Abinav — Everbloom Kingdom.
"""
from __future__ import annotations

import sys

from cli import main

if __name__ == "__main__":
    sys.exit(main())
