"""Cookie database layer for the Everbloom Cookie Name Checker.

Handles loading and saving the JSON-based cookie database (cookies.json).
No external dependencies — Python 3 standard library only.
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List

DEFAULT_DATABASE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cookies.json")


class CookieDatabaseError(Exception):
    """Raised when the cookie database cannot be loaded or saved."""


def load_database(path: str = DEFAULT_DATABASE_PATH) -> Dict[str, Any]:
    """Load and validate the cookie database JSON file."""
    if not os.path.exists(path):
        raise CookieDatabaseError(f"Database file not found: {path}")
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except json.JSONDecodeError as exc:
        raise CookieDatabaseError(f"Invalid JSON in database: {exc}") from exc
    except OSError as exc:
        raise CookieDatabaseError(f"Could not read database file: {exc}") from exc

    if not isinstance(data, dict):
        raise CookieDatabaseError("Database root must be a JSON object")
    if "metadata" not in data or not isinstance(data["metadata"], dict):
        raise CookieDatabaseError("Database missing required 'metadata' object")
    if "cookies" not in data or not isinstance(data["cookies"], list):
        raise CookieDatabaseError("Database missing required 'cookies' array")
    return data


def save_database(data: Dict[str, Any], path: str = DEFAULT_DATABASE_PATH) -> None:
    """Persist the cookie database back to JSON (pretty-printed, UTF-8)."""
    try:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
    except OSError as exc:
        raise CookieDatabaseError(f"Could not write database file: {exc}") from exc


def all_cookies(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Return the list of cookie entries."""
    return data.get("cookies", [])


def metadata(data: Dict[str, Any]) -> Dict[str, Any]:
    """Return the database metadata block."""
    return data.get("metadata", {})


def supported_games(data: Dict[str, Any]) -> List[str]:
    """Return the list of supported games declared in the database."""
    return data.get("metadata", {}).get("supported_games", [])
