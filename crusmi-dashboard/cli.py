"""CRUSMI Training Dashboard — command line interface.

Standard library only. Lets the captain and coach read the dashboard from
the terminal and log real training/match records into the JSON data files.

Examples:
    python3 cli.py status
    python3 cli.py squad
    python3 cli.py log-training --member "Shadow Milk Cookie" \
        --session "Trickster's Ladder drills" --minutes 45 --rating 8 \
        --focus coordination,endurance
    python3 cli.py record-match --opponent "Training Scrimmage Squad" \
        --result W --score "3-1"
    python3 cli.py add-member --name "Cookie Name" --role "Striker" --position "Front"
    python3 cli.py set-member --member "Cookie Name" --availability limited
"""

from __future__ import annotations

import argparse
import sys

import crusmi_core as core

BLUE = "\033[38;5;62m"
GOLD = "\033[38;5;220m"
WHITE = "\033[37m"
BOLD = "\033[1m"
DIM = "\033[2m"
RESET = "\033[0m"

BANNER = f"""
{BLUE}{BOLD}╔══════════════════════════════════════════════════╗{RESET}
{BLUE}{BOLD}║   CRUSMI Training Dashboard                     ║{RESET}
{BLUE}{BOLD}║   One Run. One Dream. One United.               ║{RESET}
{BLUE}{BOLD}║   Cookie Runners United Shadow Milk India       ║{RESET}
{BLUE}{BOLD}╚══════════════════════════════════════════════════╝{RESET}
{GOLD}   United Stadium · Trichy, Tamil Nadu, India{RESET}
{DIM}   Fictional CRUSMI continuity — separate from official Cookie Run canon.{RESET}
"""


def _use_color() -> bool:
    return sys.stdout.isatty()


def c(text: str, color: str) -> str:
    return f"{color}{text}{RESET}" if _use_color() else text


def cmd_status(_args: argparse.Namespace) -> int:
    dash = core.build_dashboard()
    team = dash["team"]
    meta = dash["metadata"]

    print(BANNER)
    print(c(f"  Team:      {meta['full_name']}", BLUE))
    print(c(f"  Captain:   {meta['captain']}", BLUE))
    print(c(f"  Coach:     {meta['head_coach']}", BLUE))
    print(c(f"  Stadium:   {meta['stadium']} — {meta['location']}", BLUE))
    print()

    rec = team["record"]
    print(c("  TEAM SNAPSHOT", GOLD))
    print(f"    Squad size        : {team['squad_size']} ({team['active_members']} active)")
    print(f"    Avg readiness     : {team['avg_readiness']}%")
    print(f"    Sessions (7d)     : {team['sessions_7d']} ({team['minutes_7d']} minutes)")
    print(f"    Best form         : {team['best_form'] or '—'}")
    print(f"    Record            : {rec['wins']}W {rec['draws']}D {rec['losses']}L ({team['win_rate']}% win rate)")
    next_match = team["next_match"]
    print(
        "    Next match        : "
        + (f"{next_match['opponent']} on {next_match['date']} ({next_match['competition']})" if next_match else "none logged")
    )
    print()

    print(c("  SQUAD READINESS", GOLD))
    if not dash["members"]:
        print(c("    No squad members recorded yet.", DIM))
    for member in dash["members"]:
        p = member["performance"]
        print(
            f"    {member['name']:<24} {p['readiness']:>5.1f}%  {p['band']:<18} "
            f"7d:{p['sessions_7d']}s/{p['minutes_7d']}m  rating:{p['avg_rating_14d']}"
        )
        for flag in p["flags"]:
            print(c(f"        ! {flag}", BLUE))
    print()

    if dash["alerts"]:
        print(c("  COACH ALERTS", GOLD))
        for alert in dash["alerts"]:
            print(f"    - {alert['member']}: {alert['message']}")
        print()

    print(c("  Recent training", GOLD))
    if not dash["training_log"]:
        print(c("    No training sessions logged yet.", DIM))
    for entry in dash["training_log"][:8]:
        sim = c(" [sample]", BLUE) if entry.get("simulated") else ""
        print(
            f"    {entry['date']}  {entry.get('member_name', entry['member']):<24} "
            f"{entry['session'][:34]:<34} {entry['minutes']:>3}m  rating {entry['rating']}{sim}"
        )
    print()

    print(c("  Recent matches", GOLD))
    if not dash["matches"]:
        print(c("    No matches recorded yet.", DIM))
    for match in dash["matches"][:8]:
        sim = c(" [sample]", BLUE) if match.get("simulated") else ""
        print(
            f"    {match['date']}  {match['result']}  {match['opponent'][:30]:<30} "
            f"{match.get('score') or '—':<8} {match['competition']}{sim}"
        )
    print()
    return 0


def cmd_squad(_args: argparse.Namespace) -> int:
    squad = core.load_squad()
    print(BANNER)
    for member in squad["members"]:
        print(
            f"  {member['name']:<24} {member['role']:<28} "
            f"{member.get('position') or '—':<12} {member.get('availability', 'fit')}"
        )
        if member.get("notes"):
            print(c(f"      {member['notes']}", DIM))
    print()
    return 0


def cmd_log_training(args: argparse.Namespace) -> int:
    entry = core.add_training_entry(
        member_name=args.member,
        session=args.session,
        minutes=args.minutes,
        rating=args.rating,
        date_str=args.date,
        focus=[f for f in (args.focus or "").split(",") if f.strip()],
        notes=args.notes or "",
        simulated=args.simulated,
    )
    print(c("Training session logged:", GOLD))
    print(f"  {entry['date']}  {entry['member_name']}  {entry['session']}  ({entry['minutes']} min, rating {entry['rating']})")
    return 0


def cmd_record_match(args: argparse.Namespace) -> int:
    match = core.record_match(
        opponent=args.opponent,
        result=args.result,
        score=args.score or "",
        date_str=args.date,
        competition=args.competition,
        venue=args.venue,
        notes=args.notes or "",
        simulated=args.simulated,
    )
    print(c("Match recorded:", GOLD))
    print(f"  {match['date']}  {match['result']} vs {match['opponent']}  {match.get('score') or '—'}  ({match['competition']})")
    return 0


def cmd_add_member(args: argparse.Namespace) -> int:
    member = core.add_member(
        name=args.name,
        role=args.role,
        role_type=args.role_type,
        position=args.position or "",
        availability=args.availability,
        notes=args.notes or "",
    )
    print(c("Squad member added:", GOLD))
    print(f"  {member['name']} — {member['role']} ({member['role_type']})")
    return 0


def cmd_set_member(args: argparse.Namespace) -> int:
    fields = {
        key: value
        for key, value in {
            "position": args.position,
            "role": args.role,
            "availability": args.availability,
            "status": args.status,
            "notes": args.notes,
        }.items()
        if value is not None
    }
    if not fields:
        print("Nothing to update — pass at least one field.", file=sys.stderr)
        return 1
    member = core.update_member(args.member, **fields)
    print(c("Squad member updated:", GOLD))
    print(f"  {member['name']}: {', '.join(f'{k}={v}' for k, v in fields.items())}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cli.py", description="CRUSMI Training Dashboard CLI")
    sub = parser.add_subparsers(dest="command")

    p_status = sub.add_parser("status", help="show the full team status")
    p_status.set_defaults(func=cmd_status)

    p_squad = sub.add_parser("squad", help="list the squad roster")
    p_squad.set_defaults(func=cmd_squad)

    p_train = sub.add_parser("log-training", help="log one training session")
    p_train.add_argument("--member", required=True, help="squad member name")
    p_train.add_argument("--session", required=True, help="session title")
    p_train.add_argument("--minutes", required=True, type=int, help="duration in minutes")
    p_train.add_argument("--rating", required=True, type=float, help="rating 1-10")
    p_train.add_argument("--date", default=None, help="YYYY-MM-DD (default today)")
    p_train.add_argument("--focus", default="", help="comma-separated focus areas")
    p_train.add_argument("--notes", default="", help="free-text notes")
    p_train.add_argument("--simulated", action="store_true", help="mark as sample/demo data")
    p_train.set_defaults(func=cmd_log_training)

    p_match = sub.add_parser("record-match", help="record a match result")
    p_match.add_argument("--opponent", required=True)
    p_match.add_argument("--result", required=True, choices=["W", "D", "L", "w", "d", "l"])
    p_match.add_argument("--score", default="")
    p_match.add_argument("--date", default=None, help="YYYY-MM-DD (default today)")
    p_match.add_argument("--competition", default="Friendly")
    p_match.add_argument("--venue", default="United Stadium")
    p_match.add_argument("--notes", default="")
    p_match.add_argument("--simulated", action="store_true", help="mark as sample/demo data")
    p_match.set_defaults(func=cmd_record_match)

    p_add = sub.add_parser("add-member", help="add a confirmed squad member")
    p_add.add_argument("--name", required=True)
    p_add.add_argument("--role", required=True)
    p_add.add_argument("--role-type", default="player", choices=["player", "staff"])
    p_add.add_argument("--position", default="")
    p_add.add_argument("--availability", default="fit", choices=["fit", "limited", "out"])
    p_add.add_argument("--notes", default="")
    p_add.set_defaults(func=cmd_add_member)

    p_set = sub.add_parser("set-member", help="update a squad member")
    p_set.add_argument("--member", required=True)
    p_set.add_argument("--position", default=None)
    p_set.add_argument("--role", default=None)
    p_set.add_argument("--availability", default=None, choices=["fit", "limited", "out"])
    p_set.add_argument("--status", default=None)
    p_set.add_argument("--notes", default=None)
    p_set.set_defaults(func=cmd_set_member)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    try:
        return args.func(args)
    except core.DashboardError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
