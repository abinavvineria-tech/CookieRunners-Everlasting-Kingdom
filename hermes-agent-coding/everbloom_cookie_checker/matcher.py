"""Name-matching logic for the Everbloom Cookie Name Checker.

Strategies (in priority order):
  1. Exact   — case-insensitive match on the cookie name or an alias.
  2. Partial — the query appears inside a name/alias, or vice versa.
  3. Approximate — spelling-variation detection via difflib close matches.

Never invents entries: matches are only ever reported against cookies that
exist in cookies.json.
"""
from __future__ import annotations

import difflib
from typing import Any, Dict, List

from database import all_cookies

MATCH_EXACT = "exact"
MATCH_PARTIAL = "partial"
MATCH_FUZZY = "approximate"

_MATCH_ORDER = {MATCH_EXACT: 0, MATCH_PARTIAL: 1, MATCH_FUZZY: 2}
_FUZZY_CUTOFF = 0.70
_MAX_FUZZY_SUGGESTIONS = 5


def _normalize(text: str) -> str:
    """Lowercase and collapse whitespace for comparison."""
    return " ".join(str(text).strip().lower().split())


def _cookie_names(cookie: Dict[str, Any]) -> List[str]:
    """All searchable strings for one cookie: primary name + aliases."""
    names = [cookie.get("name", "")]
    names.extend(cookie.get("aliases", []))
    return [name for name in names if name]


def search_cookies(data: Dict[str, Any], query: str) -> List[Dict[str, Any]]:
    """Search the database for a cookie name.

    Returns a list of match dicts, best match first. Each dict:
      cookie, match_type ('exact'|'partial'|'approximate'), matched_name, query.
    A cookie appears at most once, at its strongest match level.
    """
    q = _normalize(query)
    if not q:
        return []

    results: List[Dict[str, Any]] = []
    seen_ids = set()

    def add(cookie: Dict[str, Any], match_type: str, matched_name: str) -> None:
        cid = id(cookie)
        if cid in seen_ids:
            return
        seen_ids.add(cid)
        results.append(
            {
                "cookie": cookie,
                "match_type": match_type,
                "matched_name": matched_name,
                "query": query,
            }
        )

    cookies = all_cookies(data)

    # 1. Exact match (case-insensitive) on name or alias.
    for cookie in cookies:
        for name in _cookie_names(cookie):
            if _normalize(name) == q:
                add(cookie, MATCH_EXACT, name)

    # 2. Partial match: query in name, or name in query.
    for cookie in cookies:
        for name in _cookie_names(cookie):
            norm_name = _normalize(name)
            if q in norm_name or norm_name in q:
                add(cookie, MATCH_PARTIAL, name)

    # 3. Approximate / spelling-variation match via difflib.
    # Only consulted when no exact or partial match exists, so that clearly
    # unrelated queries (e.g. "Unknown Cookie") do not surface junk suggestions.
    if results:
        return results

    candidates: List[tuple] = []
    for cookie in cookies:
        for name in _cookie_names(cookie):
            candidates.append((cookie, name))

    normalized_names = [_normalize(name) for _, name in candidates]
    close_matches = difflib.get_close_matches(
        q, normalized_names, n=_MAX_FUZZY_SUGGESTIONS, cutoff=_FUZZY_CUTOFF
    )

    seen_ids = set()
    fuzzy_results: List[Dict[str, Any]] = []

    def add_fuzzy(cookie: Dict[str, Any], matched_name: str) -> None:
        cid = id(cookie)
        if cid in seen_ids:
            return
        seen_ids.add(cid)
        fuzzy_results.append(
            {
                "cookie": cookie,
                "match_type": MATCH_FUZZY,
                "matched_name": matched_name,
                "query": query,
            }
        )

    norm_to_pairs: Dict[str, List[tuple]] = {}
    for cookie, name in candidates:
        norm_to_pairs.setdefault(_normalize(name), []).append((cookie, name))

    for closed in close_matches:
        for cookie, name in norm_to_pairs.get(closed, []):
            add_fuzzy(cookie, name)

    return fuzzy_results


def format_games(cookie: Dict[str, Any]) -> str:
    """Human-readable comma-separated game list for a cookie."""
    games = cookie.get("games", [])
    return ", ".join(games) if games else "unspecified"
