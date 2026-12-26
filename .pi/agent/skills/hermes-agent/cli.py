"""Command-line interface for the Everbloom Cookie Name Checker.

Branding: Everbloom Kingdom — Royal Blue, Gold and White.
Creator: Captain Abinav
"""
from __future__ import annotations

import argparse
import os
import sys
from typing import List, Optional

from database import (
    CookieDatabaseError,
    DEFAULT_DATABASE_PATH,
    load_database,
    metadata,
    save_database,
    supported_games,
)
from matcher import MATCH_EXACT, MATCH_FUZZY, MATCH_PARTIAL, format_games, search_cookies

# ANSI colour palette (Everbloom: Royal Blue, Gold, White)
COLOR_ROYAL_BLUE = "\033[38;5;62m"
COLOR_GOLD = "\033[38;5;220m"
COLOR_WHITE = "\033[37m"
COLOR_RESET = "\033[0m"
COLOR_BOLD = "\033[1m"
COLOR_DIM = "\033[2m"

APP_NAME = "Everbloom Cookie Name Checker"
CREATOR = "Captain Abinav"


def _supports_color() -> bool:
    return sys.stdout.isatty() and os.environ.get("NO_COLOR", "") == ""


def _colorize(text: str, color: str, enabled: bool) -> str:
    return f"{color}{text}{COLOR_RESET}" if enabled else text


import os  # noqa: E402  (kept after stdlib imports for readability)


def banner(use_color: bool) -> str:
    lines = [
        _colorize("╔════════════════════════════════════════════╗", COLOR_ROYAL_BLUE, use_color),
        _colorize("║   ", COLOR_ROYAL_BLUE, use_color)
        + _colorize("Everbloom Cookie Name Checker", COLOR_GOLD, use_color)
        + _colorize("   ║", COLOR_ROYAL_BLUE, use_color),
        _colorize("║   ", COLOR_ROYAL_BLUE, use_color)
        + _colorize("One Kingdom. Every Cookie. One Bloom.", COLOR_WHITE, use_color)
        + _colorize("   ║", COLOR_ROYAL_BLUE, use_color),
        _colorize("║   ", COLOR_ROYAL_BLUE, use_color)
        + _colorize(f"by {CREATOR}", COLOR_WHITE, use_color)
        + _colorize(" " * (24 - len(CREATOR)), COLOR_ROYAL_BLUE, use_color)
        + _colorize("║", COLOR_ROYAL_BLUE, use_color),
        _colorize("╚════════════════════════════════════════════╝", COLOR_ROYAL_BLUE, use_color),
    ]
    return "\n".join(lines)


def _print_result_block(match: dict, use_color: bool) -> None:
    cookie = match["cookie"]
    match_type = match["match_type"]
    name_label = _colorize("Cookie name:", COLOR_ROYAL_BLUE, use_color) + " " + match["query"]
    print(name_label)

    if match_type == MATCH_EXACT:
        result = _colorize("Result: FOUND!", COLOR_GOLD, use_color) + "  " + _colorize("Exact match", COLOR_WHITE, use_color)
    elif match_type == MATCH_PARTIAL:
        result = (
            _colorize("Result: FOUND (partial match)!", COLOR_GOLD, use_color)
            + "  "
            + _colorize(f"Matched name: {match['matched_name']}", COLOR_WHITE, use_color)
        )
    else:
        result = (
            _colorize("Result: FOUND (approximate spelling match)!", COLOR_GOLD, use_color)
            + "  "
            + _colorize(f"Closest match: {match['matched_name']}", COLOR_WHITE, use_color)
        )
    print(result)

    games = format_games(cookie)
    print(_colorize("Game:", COLOR_ROYAL_BLUE, use_color) + " " + games)
    print(
        _colorize("Match type:", COLOR_ROYAL_BLUE, use_color)
        + " "
        + _colorize(match_type.title(), COLOR_WHITE, use_color)
    )

    source = cookie.get("source", "")
    notes = cookie.get("notes", "")
    if source:
        print(_colorize("Source:", COLOR_ROYAL_BLUE, use_color) + " " + source)
    if notes:
        print(_colorize("Note:", COLOR_ROYAL_BLUE, use_color) + " " + notes)
    print(_colorize("Status: Available in database.", COLOR_WHITE, use_color))


def print_no_match(query: str, use_color: bool, db_info: str = "") -> None:
    print(_colorize("Cookie name:", COLOR_ROYAL_BLUE, use_color) + " " + query)
    print(_colorize("Result: NOT FOUND!", COLOR_ROYAL_BLUE, use_color))
    print(_colorize("No matching cookie was found in the available database.", COLOR_WHITE, use_color))
    print(
        _colorize(
            "This database is incomplete — the cookie may still exist in the game.",
            COLOR_DIM,
            use_color,
        )
    )
    if db_info:
        print(db_info)


def list_all_cookies(data: dict, use_color: bool) -> None:
    cookies = data.get("cookies", [])
    meta = metadata(data)
    print(_colorize("All known cookies in database", COLOR_ROYAL_BLUE, use_color))
    print(_colorize(f"Source note: {meta.get('completeness', '')}", COLOR_DIM, use_color))
    print()
    for cookie in cookies:
        name = _colorize(cookie.get("name", "Unknown"), COLOR_WHITE, use_color)
        games = format_games(cookie)
        aliases = cookie.get("aliases", [])
        alias_text = f" ({', '.join(aliases)})" if aliases else ""
        print(f"  • {name}{alias_text}  [{games}]")
    print()
    print(_colorize(f"Total entries: {len(cookies)}", COLOR_GOLD, use_color))


def print_database_info(data: dict, use_color: bool) -> None:
    meta = metadata(data)
    print(_colorize("Everbloom Cookie Name Database — information", COLOR_ROYAL_BLUE, use_color))
    print(f"  Title:        {meta.get('title', '—')}")
    print(f"  Creator:      {meta.get('creator', '—')}")
    print(f"  Version:      {meta.get('version', '—')}")
    print(f"  Last updated: {meta.get('last_updated', '—')}")
    print(f"  Theme:        {meta.get('theme', '—')}")
    print(f"  Source:       {meta.get('source', '—')}")
    print(f"  Supported games: {', '.join(supported_games(data))}")
    print()
    print(_colorize("Disclaimer:", COLOR_GOLD, use_color) + " " + meta.get("disclaimer", ""))


def _interactive_menu(data: dict, use_color: bool) -> None:
    while True:
        print()
        print(_colorize("═══ Main Menu ═══", COLOR_ROYAL_BLUE, use_color))
        print("  1. Search a cookie name")
        print("  2. Search multiple cookie names (comma-separated)")
        print("  3. List all known cookies")
        print("  4. Show database information")
        print("  5. Exit")
        choice = input(_colorize("Choose an option: ", COLOR_GOLD, use_color)).strip()

        if choice == "1":
            name = input(_colorize("Enter cookie name: ", COLOR_GOLD, use_color)).strip()
            if name:
                _run_search(data, name, use_color)
        elif choice == "2":
            raw = input(_colorize("Enter names (comma-separated): ", COLOR_GOLD, use_color)).strip()
            if raw:
                for part in [p.strip() for p in raw.split(",") if p.strip()]:
                    _run_search(data, part, use_color)
                    print()
        elif choice == "3":
            list_all_cookies(data, use_color)
        elif choice == "4":
            print_database_info(data, use_color)
        elif choice == "5":
            print(_colorize("Farewell from Everbloom Kingdom! 🌸🍪", COLOR_WHITE, use_color))
            break
        else:
            print(_colorize("Invalid option, please try again.", COLOR_ROYAL_BLUE, use_color))


def _run_search(data: dict, query: str, use_color: bool) -> None:
    matches = search_cookies(data, query)
    if matches:
        for match in matches:
            _print_result_block(match, use_color)
            print()
    else:
        print_no_match(query, use_color)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="everbloom-cookie-checker",
        description=f"{APP_NAME} — by {CREATOR}. Checks whether a Cookie Run cookie name exists in the database.",
    )
    parser.add_argument("name", nargs="?", help="Cookie name to search for")
    parser.add_argument(
        "--names",
        help="Search multiple names at once, comma-separated",
    )
    parser.add_argument("--list", action="store_true", help="List all known cookies")
    parser.add_argument("--info", action="store_true", help="Show database source and metadata")
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable ANSI colours (useful for non-TTY / logs)",
    )
    parser.add_argument("--db", default=None, help="Path to a custom cookies.json database")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    use_color = not args.no_color and _supports_color()

    db_path = args.db or DEFAULT_DATABASE_PATH
    try:
        data = load_database(db_path)
    except CookieDatabaseError as exc:
        print(_colorize(f"Database error: {exc}", COLOR_ROYAL_BLUE, use_color), file=sys.stderr)
        print(
            _colorize(
                "Tip: create/update cookies.json in this folder (see README.md).",
                COLOR_DIM,
                use_color,
            ),
            file=sys.stderr,
        )
        return 1

    print(banner(use_color))
    print()

    if args.info:
        print_database_info(data, use_color)
        return 0

    if args.list:
        list_all_cookies(data, use_color)
        return 0

    queries: List[str] = []
    if args.names:
        queries.extend([p.strip() for p in args.names.split(",") if p.strip()])
    if args.name:
        queries.append(args.name)

    if queries:
        for query in queries:
            _run_search(data, query, use_color)
            print()
        return 0

    _interactive_menu(data, use_color)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
