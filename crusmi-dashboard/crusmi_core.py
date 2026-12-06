"""CRUSMI Training Dashboard — core data layer (Python standard library only).

CRUSMI = Cookie Runners United Shadow Milk India.
This module owns the squad roster, training log and match records for the
fictional CRUSMI continuity. It is kept separate from official Cookie Run
canon and contains no external dependencies.

Data files (editable JSON, all under ./data):
    squad.json         roster + team metadata
    training_log.json  training sessions
    matches.json       match records
"""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
SQUAD_FILE = DATA_DIR / "squad.json"
TRAINING_FILE = DATA_DIR / "training_log.json"
MATCHES_FILE = DATA_DIR / "matches.json"

# Readiness formula weights (documented in README.md).
W_VOLUME = 0.35
W_PERFORMANCE = 0.30
W_CONSISTENCY = 0.35

# Thresholds that decide the readiness band of a player.
BANDS = (
    (85, "Peak Condition"),
    (70, "Match Sharp"),
    (50, "Training Hard"),
    (25, "Building Form"),
    (1, "Needs Focus"),
    (0, "No Sessions Logged"),
)


class DashboardError(RuntimeError):
    """Raised for malformed data files or invalid user input."""


# --------------------------------------------------------------------------
# JSON helpers
# --------------------------------------------------------------------------
def _read_json(path: Path) -> dict:
    if not path.exists():
        raise DashboardError(f"Data file not found: {path}")
    try:
        with path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except json.JSONDecodeError as exc:
        raise DashboardError(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise DashboardError(f"Expected a JSON object in {path}")
    return payload


def _write_json(path: Path, payload: dict) -> None:
    """Write JSON atomically so a crash never leaves a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    tmp.replace(path)


# --------------------------------------------------------------------------
# Loaders
# --------------------------------------------------------------------------
def load_squad() -> dict:
    squad = _read_json(SQUAD_FILE)
    if "metadata" not in squad or "members" not in squad:
        raise DashboardError("squad.json must contain 'metadata' and 'members'")
    squad.setdefault("members", [])
    return squad


def load_training() -> dict:
    training = _read_json(TRAINING_FILE)
    training.setdefault("entries", [])
    return training


def load_matches() -> dict:
    matches = _read_json(MATCHES_FILE)
    matches.setdefault("matches", [])
    return matches


def find_member(squad: dict, name: str) -> dict | None:
    """Case-insensitive lookup by member name or id."""
    needle = (name or "").strip().lower()
    if not needle:
        return None
    for member in squad["members"]:
        if member.get("id", "").lower() == needle:
            return member
        if member.get("name", "").lower() == needle:
            return member
    return None


def _member_name(squad: dict, member_id: str) -> str:
    for member in squad["members"]:
        if member.get("id") == member_id:
            return member.get("name", member_id)
    return member_id


# --------------------------------------------------------------------------
# Readiness computation
# --------------------------------------------------------------------------
def _parse_date(value: str) -> date | None:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def member_performance(member: dict, entries: list[dict], today: date) -> dict:
    """Compute readiness, form band and training flags for one squad member."""
    member_id = member.get("id", "")
    mine = [e for e in entries if e.get("member") == member_id]
    window_7 = today - timedelta(days=6)
    window_14 = today - timedelta(days=13)

    recent_7 = [e for e in mine if (_d := _parse_date(e.get("date", ""))) and window_7 <= _d <= today]
    recent_14 = [e for e in mine if (_d := _parse_date(e.get("date", ""))) and window_14 <= _d <= today]

    minutes_7 = sum(int(e.get("minutes", 0) or 0) for e in recent_7)
    minutes_14 = sum(int(e.get("minutes", 0) or 0) for e in recent_14)
    sessions_7 = len(recent_7)
    sessions_14 = len(recent_14)
    active_days = len({e.get("date") for e in recent_14 if e.get("date")})

    ratings = [float(e.get("rating", 0) or 0) for e in recent_14 if e.get("rating")]
    avg_rating = round(sum(ratings) / len(ratings), 2) if ratings else 0.0

    volume_score = min(100.0, sessions_7 * 25.0)
    performance_score = min(100.0, avg_rating * 10.0)
    consistency_score = min(100.0, active_days * 12.5)
    readiness = round(
        W_VOLUME * volume_score
        + W_PERFORMANCE * performance_score
        + W_CONSISTENCY * consistency_score,
        1,
    )

    band = next(label for threshold, label in BANDS if readiness >= threshold)

    dated = sorted(
        (d for d in (_parse_date(e.get("date", "")) for e in mine) if d),
        reverse=True,
    )
    last_session = dated[0].isoformat() if dated else None
    days_since = (today - dated[0]).days if dated else None

    flags: list[str] = []
    availability = member.get("availability", "fit")
    if availability != "fit":
        flags.append(f"Availability: {availability}")
    if not mine:
        flags.append("No training sessions logged yet")
    elif days_since is not None and days_since >= 7:
        flags.append(f"{days_since} days since last session")
    if minutes_7 == 0 and mine:
        flags.append("No sessions in the last 7 days")
    if minutes_7 > 300:
        flags.append(f"Heavy load ({minutes_7} min in 7 days) — consider recovery")
    if minutes_7 and minutes_7 < 60:
        flags.append("Light week — training volume below target")

    return {
        "member_id": member_id,
        "readiness": readiness,
        "band": band,
        "sessions_7d": sessions_7,
        "sessions_14d": sessions_14,
        "minutes_7d": minutes_7,
        "minutes_14d": minutes_14,
        "active_days_14d": active_days,
        "avg_rating_14d": avg_rating,
        "last_session": last_session,
        "days_since_last": days_since,
        "flags": flags,
    }


def _team_summary(squad: dict, entries: list[dict], matches: list[dict], today: date) -> dict:
    members = squad["members"]
    performances = [member_performance(m, entries, today) for m in members]
    window_7 = today - timedelta(days=6)
    recent = [
        e for e in entries if (_d := _parse_date(e.get("date", ""))) and window_7 <= _d <= today
    ]
    minutes_7 = sum(int(e.get("minutes", 0) or 0) for e in recent)

    rated = [p for p in performances if p["sessions_14d"] > 0]
    avg_readiness = round(sum(p["readiness"] for p in rated) / len(rated), 1) if rated else 0.0
    best = max(rated, key=lambda p: p["readiness"], default=None)
    worst = min(rated, key=lambda p: p["readiness"], default=None)

    wins = sum(1 for m in matches if m.get("result") == "W")
    draws = sum(1 for m in matches if m.get("result") == "D")
    losses = sum(1 for m in matches if m.get("result") == "L")
    played = wins + draws + losses

    upcoming = sorted(
        (m for m in matches if (_d := _parse_date(m.get("date", ""))) and _d >= today),
        key=lambda m: m.get("date", ""),
    )

    return {
        "squad_size": len(members),
        "active_members": sum(1 for m in members if m.get("status", "active") == "active"),
        "sessions_7d": len(recent),
        "minutes_7d": minutes_7,
        "avg_readiness": avg_readiness,
        "best_form": _member_name(squad, best["member_id"]) if best else None,
        "needs_attention": [
            _member_name(squad, p["member_id"])
            for p in performances
            if p["flags"] and p["sessions_14d"] >= 0
        ],
        "record": {"wins": wins, "draws": draws, "losses": losses, "played": played},
        "win_rate": round(wins / played * 100, 1) if played else 0.0,
        "next_match": upcoming[0] if upcoming else None,
        "total_sessions": len(entries),
        "total_matches": len(matches),
    }


def build_dashboard(today: date | None = None) -> dict:
    """Assemble the full dashboard payload consumed by the web UI and CLI."""
    today = today or date.today()
    squad = load_squad()
    training = load_training()
    matches_doc = load_matches()

    entries = training["entries"]
    matches = matches_doc["matches"]

    member_rows = []
    for member in squad["members"]:
        performance = member_performance(member, entries, today)
        member_rows.append({**member, "performance": performance})

    alerts: list[dict] = []
    for row in member_rows:
        for flag in row["performance"]["flags"]:
            alerts.append(
                {
                    "level": "warn" if row.get("status") == "active" else "info",
                    "member": row.get("name"),
                    "message": flag,
                }
            )
    if not squad["members"]:
        alerts.append(
            {
                "level": "info",
                "member": "Squad",
                "message": "No squad members recorded yet — add them with 'cli.py add-member'.",
            }
        )

    def _sort_key(item: dict, field: str = "date") -> tuple:
        return (item.get(field, ""), item.get("logged_at", ""))

    return {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "today": today.isoformat(),
        "metadata": squad["metadata"],
        "team": _team_summary(squad, entries, matches, today),
        "members": member_rows,
        "training_log": sorted(entries, key=_sort_key, reverse=True),
        "matches": sorted(matches, key=_sort_key, reverse=True),
        "alerts": alerts,
        "formula": {
            "weights": {"volume": W_VOLUME, "performance": W_PERFORMANCE, "consistency": W_CONSISTENCY},
            "volume": "sessions in last 7 days x 25 (max 100)",
            "performance": "average session rating (1-10) x 10",
            "consistency": "active training days in last 14 days x 12.5 (max 100)",
            "bands": {str(threshold): label for threshold, label in BANDS},
        },
    }


# --------------------------------------------------------------------------
# Mutations
# --------------------------------------------------------------------------
def _validate_date(value: str) -> str:
    parsed = _parse_date(value)
    if not parsed:
        raise DashboardError(f"Invalid date '{value}' — use YYYY-MM-DD")
    return parsed.isoformat()


def add_training_entry(
    member_name: str,
    session: str,
    minutes: int,
    rating: float,
    date_str: str | None = None,
    focus: list[str] | None = None,
    notes: str = "",
    simulated: bool = False,
) -> dict:
    squad = load_squad()
    member = find_member(squad, member_name)
    if not member:
        raise DashboardError(
            f"Unknown squad member '{member_name}'. Add the member first with 'cli.py add-member'."
        )
    if not session.strip():
        raise DashboardError("Session name cannot be empty")
    try:
        minutes = int(minutes)
    except (TypeError, ValueError) as exc:
        raise DashboardError("Minutes must be a whole number") from exc
    if minutes <= 0 or minutes > 600:
        raise DashboardError("Minutes must be between 1 and 600")
    try:
        rating = float(rating)
    except (TypeError, ValueError) as exc:
        raise DashboardError("Rating must be a number between 1 and 10") from exc
    if not 1 <= rating <= 10:
        raise DashboardError("Rating must be between 1 and 10")

    training = load_training()
    entry = {
        "id": f"tr-{uuid.uuid4().hex[:8]}",
        "date": _validate_date(date_str or date.today().isoformat()),
        "member": member["id"],
        "member_name": member["name"],
        "session": session.strip(),
        "focus": [f.strip() for f in (focus or []) if f and f.strip()],
        "minutes": minutes,
        "rating": rating,
        "notes": notes.strip(),
        "simulated": bool(simulated),
        "logged_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    training["entries"].append(entry)
    _write_json(TRAINING_FILE, training)
    return entry


def record_match(
    opponent: str,
    result: str,
    score: str = "",
    date_str: str | None = None,
    competition: str = "Friendly",
    venue: str = "United Stadium",
    notes: str = "",
    simulated: bool = False,
) -> dict:
    result = (result or "").strip().upper()
    if result not in {"W", "D", "L"}:
        raise DashboardError("Result must be W (win), D (draw) or L (loss)")
    if not opponent.strip():
        raise DashboardError("Opponent cannot be empty")

    matches = load_matches()
    match = {
        "id": f"mx-{uuid.uuid4().hex[:8]}",
        "date": _validate_date(date_str or date.today().isoformat()),
        "opponent": opponent.strip(),
        "result": result,
        "score": score.strip(),
        "competition": competition.strip() or "Friendly",
        "venue": venue.strip() or "United Stadium",
        "notes": notes.strip(),
        "simulated": bool(simulated),
        "logged_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    matches["matches"].append(match)
    _write_json(MATCHES_FILE, matches)
    return match


def add_member(
    name: str,
    role: str,
    role_type: str = "player",
    position: str = "",
    availability: str = "fit",
    notes: str = "",
) -> dict:
    name = (name or "").strip()
    if not name:
        raise DashboardError("Member name cannot be empty")
    role = (role or "").strip()
    if not role:
        raise DashboardError("Role cannot be empty")
    if role_type not in {"player", "staff"}:
        raise DashboardError("Role type must be 'player' or 'staff'")
    if availability not in {"fit", "limited", "out"}:
        raise DashboardError("Availability must be 'fit', 'limited' or 'out'")

    squad = load_squad()
    if find_member(squad, name):
        raise DashboardError(f"'{name}' is already on the squad roster")
    member = {
        "id": f"m-{uuid.uuid4().hex[:8]}",
        "name": name,
        "role": role,
        "role_type": role_type,
        "position": position.strip(),
        "availability": availability,
        "status": "active",
        "notes": notes.strip(),
        "added_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    squad["members"].append(member)
    _write_json(SQUAD_FILE, squad)
    return member


def update_member(member_name: str, **fields) -> dict:
    """Update allowed squad fields: position, role, availability, status, notes."""
    squad = load_squad()
    member = find_member(squad, member_name)
    if not member:
        raise DashboardError(f"Unknown squad member '{member_name}'")
    allowed = {"position", "role", "availability", "status", "notes"}
    unknown = set(fields) - allowed
    if unknown:
        raise DashboardError(f"Cannot update field(s): {', '.join(sorted(unknown))}")
    if "availability" in fields and fields["availability"] not in {"fit", "limited", "out"}:
        raise DashboardError("Availability must be 'fit', 'limited' or 'out'")
    for key, value in fields.items():
        member[key] = value.strip() if isinstance(value, str) else value
    member["updated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    _write_json(SQUAD_FILE, squad)
    return member
