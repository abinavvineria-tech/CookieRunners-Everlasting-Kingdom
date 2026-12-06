"""Everbloom SSH command-line interface.

Commands::

    everbloom-ssh                  TUI on a TTY, dashboard summary otherwise
    everbloom-ssh add NAME --host H --user U [--auth key|password|agent] [--key PATH]
    everbloom-ssh list | show NAME | edit NAME ... | remove NAME [--yes]
    everbloom-ssh trust NAME [--fingerprint SHA256:...]
    everbloom-ssh verify NAME
    everbloom-ssh connect NAME [--command CMD | --shell]
    everbloom-ssh exec NAME CMD...
    everbloom-ssh keygen [--type ed25519|rsa] [--out PATH] [--passphrase]
    everbloom-ssh keys list | pub PATH | import SRC [--dest PATH]
    everbloom-ssh sftp NAME ls|upload|download|mkdir|rename|rm|stat ...
    everbloom-ssh forward local NAME ... | forward remote NAME ...
    everbloom-ssh logs [--limit N] [--profile NAME] [--clear --yes]
    everbloom-ssh config show|path|init|set KEY VALUE
    everbloom-ssh tui | gui | version

Passwords/passphrases are collected with ``getpass`` only, are never
stored in profiles, and never appear in logs or history.
"""

from __future__ import annotations

import argparse
import getpass
import json
import sys
import time
from pathlib import Path

from everbloom_ssh import APP_NAME, EDITION, MOTTO, TAGLINE, __version__
from everbloom_ssh.core.config import AppConfig
from everbloom_ssh.core.errors import (
    ChangedHostKeyError,
    EverbloomSSHError,
    UnknownHostKeyError,
)
from everbloom_ssh.core.theme import Ansi, banner, use_color
from everbloom_ssh.connections.manager import SSHConnection
from everbloom_ssh.forwarding.manager import ForwardingManager
from everbloom_ssh.logging.history import HistoryStore, entry_for_profile
from everbloom_ssh.profiles.models import ServerProfile
from everbloom_ssh.profiles.store import ProfileStore
from everbloom_ssh.security import hostkey as hostkey_mod
from everbloom_ssh.security import keys as keys_mod

try:  # Rich is a core dependency, but the CLI must still work without it.
    from rich.console import Console

    _CONSOLE = Console(markup=False, highlight=False)
except Exception:  # pragma: no cover
    _CONSOLE = None  # type: ignore[assignment]


def out(text: str = "") -> None:
    if _CONSOLE is not None:
        _CONSOLE.print(text, markup=False, highlight=False)
    else:
        print(text)


def err(text: str) -> None:
    message = f"✗ {text}"
    if use_color():
        print(Ansi.error(message), file=sys.stderr)
    else:
        print(message, file=sys.stderr)


def _header() -> None:
    if use_color():
        out(Ansi.gold(banner()))
    else:
        out(banner())


def _confirm(prompt: str) -> bool:
    try:
        answer = input(f"{prompt} [y/N]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return False
    return answer in ("y", "yes")


# ---------------------------------------------------------------------------
# Shared connection helper (CLI credential prompts + history logging)
# ---------------------------------------------------------------------------

def _cli_provider(profile: ServerProfile):
    def provider(kind: str) -> str | None:
        if kind == "password":
            return getpass.getpass(f"Password for {profile.username}@{profile.host}: ")
        if kind == "key_passphrase":
            return getpass.getpass(f"Passphrase for key {profile.key_path}: ")
        return None

    return provider


def open_connection(
    store: ProfileStore,
    config: AppConfig,
    name: str,
    history: HistoryStore | None = None,
    quiet: bool = False,
) -> tuple[ServerProfile, SSHConnection]:
    """Connect to profile *name*, recording success/failure in history."""
    profile = store.get(name)
    conn = SSHConnection(profile, config=config, credential_provider=_cli_provider(profile))
    started = time.monotonic()
    try:
        conn.connect()
    except UnknownHostKeyError as exc:
        if history:
            history.append(entry_for_profile(profile, "failure", f"unknown host key {exc.fingerprint}", time.monotonic() - started))
        raise
    except ChangedHostKeyError as exc:
        if history:
            history.append(entry_for_profile(profile, "failure", f"CHANGED host key {exc.fingerprint}", time.monotonic() - started))
        raise
    except EverbloomSSHError as exc:
        if history:
            history.append(entry_for_profile(profile, "failure", str(exc)[:300], time.monotonic() - started))
        raise
    if history:
        history.append(entry_for_profile(profile, "success", conn.remote_version or "", time.monotonic() - started))
    if not quiet:
        mark = "●" if use_color() else "*"
        out(f"{mark} Connected to {profile.name} ({profile.target()})")
        if conn.remote_version:
            out(f"  {conn.remote_version}")
    return profile, conn


def _close_with_history(conn: SSHConnection, history: HistoryStore | None) -> None:
    profile = conn.profile
    was_connected = conn.is_connected
    conn.disconnect()
    if history and was_connected:
        history.append(entry_for_profile(profile, "disconnect", "session closed"))


# ---------------------------------------------------------------------------
# Profile commands
# ---------------------------------------------------------------------------

def cmd_add(args, config: AppConfig, store: ProfileStore) -> int:
    profile = ServerProfile(
        name=args.name,
        host=args.host,
        username=args.user or getpass.getuser(),
        port=args.port,
        auth_type=args.auth,
        key_path=args.key,
        connect_timeout=args.timeout,
        keepalive=args.keepalive,
        description=args.description or "",
    )
    store.add(profile, overwrite=args.overwrite)
    out(f"✓ Added profile {profile.name!r} -> {profile.target()} (auth: {profile.auth_type})")
    return 0


def _profile_row(p: ServerProfile) -> str:
    key = f" key={p.key_path}" if p.key_path else ""
    return f"{p.name:<24} {p.target():<36} auth={p.auth_type}{key}"


def cmd_list(args, config: AppConfig, store: ProfileStore) -> int:
    profiles = store.list()
    if getattr(args, "json", False):
        out(json.dumps([p.to_dict() for p in profiles], indent=2))
        return 0
    if not profiles:
        out("No profiles yet. Add one with:")
        out("  everbloom-ssh add <name> --host <host> --user <user> --auth key --key ~/.ssh/id_ed25519")
        out("Tip: run 'everbloom-ssh trust <name>' before the first connect.")
        return 0
    _header()
    out(f"  {len(profiles)} profile(s) — {MOTTO}")
    out("")
    for profile in profiles:
        out("  " + _profile_row(profile))
    return 0


def cmd_show(args, config: AppConfig, store: ProfileStore) -> int:
    p = store.get(args.name)
    out(f"Profile:    {p.name}")
    out(f"Target:     {p.target()}")
    out(f"Auth:       {p.auth_type}" + (f" (key: {p.key_path})" if p.key_path else ""))
    out(f"Timeout:    {p.connect_timeout}s   Keepalive: {p.keepalive}s")
    if p.description:
        out(f"About:      {p.description}")
    out("Passwords/passphrases are never stored in profiles.")
    return 0


def cmd_edit(args, config: AppConfig, store: ProfileStore) -> int:
    p = store.get(args.name)
    data = p.to_dict()
    updates = {
        "host": args.host,
        "port": args.port,
        "username": args.user,
        "auth_type": args.auth,
        "key_path": args.key,
        "connect_timeout": args.timeout,
        "keepalive": args.keepalive,
        "description": args.description,
    }
    changed = False
    for field_name, value in updates.items():
        if value is not None:
            data[field_name] = value
            changed = True
    if not changed:
        out("Nothing to change (pass e.g. --host, --port, --user, --auth, --key).")
        return 0
    updated = ServerProfile.from_dict(data)
    store.update(updated)
    out(f"✓ Updated profile {updated.name!r} -> {updated.target()}")
    return 0


def cmd_remove(args, config: AppConfig, store: ProfileStore) -> int:
    profile = store.get(args.name)
    if not args.yes and not _confirm(f"Remove profile {profile.name!r} ({profile.target()})?"):
        out("Aborted — profile kept.")
        return 1
    store.remove(profile.name)
    out(f"✓ Removed profile {profile.name!r}")
    return 0


# ---------------------------------------------------------------------------
# Host-key trust / verify
# ---------------------------------------------------------------------------

def cmd_trust(args, config: AppConfig, store: ProfileStore) -> int:
    profile = store.get(args.name)
    captured = hostkey_mod.capture_host_key(profile.host, profile.port, timeout=profile.connect_timeout)
    status = hostkey_mod.trust_status(config.known_hosts_file, profile.host, captured.key)
    out(f"Host:       {profile.host}:{profile.port}")
    out(f"Key type:   {captured.key_type}")
    out(f"Fingerprint:{captured.fingerprint}")
    out(f"Status:     {status}")
    if status == "trusted":
        out("This host key is already trusted. Nothing to do.")
        return 0
    if status == "changed":
        err(
            "This differs from the trusted key in known_hosts. "
            "Refusing to overwrite it. If the server was legitimately "
            "reinstalled, remove the old line from known_hosts manually "
            "after verifying the new fingerprint out of band."
        )
        return 1
    if args.fingerprint:
        if args.fingerprint.strip() != captured.fingerprint:
            err(f"--fingerprint {args.fingerprint!r} does not match the server ({captured.fingerprint}). Refusing.")
            return 1
        approved = True
    elif args.yes:
        err("--yes must be combined with --fingerprint (explicit fingerprint match required).")
        return 2
    else:
        out("")
        out("Verify this fingerprint through a trusted channel (e.g. your provider's")
        out("console or server logs: `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`).")
        approved = _confirm(f"Trust {captured.fingerprint} for {profile.host}?")
    if not approved:
        out("Not trusted — connection will remain refused.")
        return 1
    added = hostkey_mod.append_trusted_host(config.known_hosts_file, profile.host, profile.port, captured.key)
    out("✓ Trusted host key written to known_hosts." if added else "Already trusted.")
    return 0


def cmd_verify(args, config: AppConfig, store: ProfileStore) -> int:
    profile = store.get(args.name)
    captured = hostkey_mod.capture_host_key(profile.host, profile.port, timeout=profile.connect_timeout)
    status = hostkey_mod.trust_status(config.known_hosts_file, profile.host, captured.key)
    out(f"Host:       {profile.host}:{profile.port}")
    out(f"Key type:   {captured.key_type}")
    out(f"Fingerprint:{captured.fingerprint}")
    out(f"Status:     {status}")
    if status == "trusted":
        out("✓ Host key matches known_hosts.")
        return 0
    if status == "changed":
        err("✗ Host key has CHANGED — investigate before connecting.")
        return 1
    err("✗ Host key is unknown — run 'everbloom-ssh trust " + profile.name + "' after verifying out of band.")
    return 1


# ---------------------------------------------------------------------------
# Connect / exec
# ---------------------------------------------------------------------------

def cmd_connect(args, config: AppConfig, store: ProfileStore) -> int:
    history = HistoryStore(config.history_file)
    profile, conn = open_connection(store, config, args.name, history)
    try:
        if args.command:
            result = conn.run_command(args.command)
            if result.stdout:
                sys.stdout.write(result.stdout)
            if result.stderr:
                sys.stderr.write(result.stderr)
            return result.exit_status or 0
        if not sys.stdin.isatty():
            err("Interactive shell needs a TTY. Use --command CMD or 'everbloom-ssh exec NAME CMD'.")
            return 2
        out("Interactive shell — type 'exit' or Ctrl-D to leave, Ctrl-C to interrupt a command.")
        return conn.interactive_shell()
    finally:
        _close_with_history(conn, history)


def cmd_exec(args, config: AppConfig, store: ProfileStore) -> int:
    history = HistoryStore(config.history_file)
    profile, conn = open_connection(store, config, args.name, history, quiet=True)
    try:
        command = " ".join(args.command)
        result = conn.run_command(command)
        if result.stdout:
            sys.stdout.write(result.stdout)
        if result.stderr:
            sys.stderr.write(result.stderr)
        return result.exit_status or 0
    finally:
        _close_with_history(conn, history)


# ---------------------------------------------------------------------------
# Keys
# ---------------------------------------------------------------------------

def _prompt_passphrase(prompt: str = "Key passphrase (empty for none): ") -> str | None:
    value = getpass.getpass(prompt)
    return value or None


def cmd_keygen(args, config: AppConfig, store: ProfileStore) -> int:
    out_path = Path(args.out).expanduser() if args.out else config.keys_dir / f"id_everbloom_{args.type}"
    passphrase: str | None = None
    if args.passphrase:
        first = getpass.getpass("New key passphrase: ")
        second = getpass.getpass("Confirm passphrase: ")
        if first != second:
            err("Passphrases do not match. Aborting — no key written.")
            return 1
        passphrase = first or None
    comment = args.comment or f"{getpass.getuser()}@everbloom-ssh"
    info = keys_mod.generate_key_pair(
        key_type=args.type,
        output_path=out_path,
        bits=args.bits,
        comment=comment,
        passphrase=passphrase,
        overwrite=args.overwrite,
    )
    out(f"✓ Generated {info.key_type} key pair")
    out(f"  Private: {info.private_path} (mode 0600)")
    out(f"  Public:  {info.public_path}")
    out(f"  Fingerprint: {info.fingerprint}")
    out(f"  Public key: {info.public_key_text}")
    return 0


def cmd_keys_list(args, config: AppConfig, store: ProfileStore) -> int:
    seen: set[Path] = set()
    rows = []
    for directory in (config.keys_dir, Path.home() / ".ssh"):
        for summary in keys_mod.list_keys(directory):
            if summary.path not in seen:
                seen.add(summary.path)
                rows.append(summary)
    if not rows:
        out("No keys found. Generate one with: everbloom-ssh keygen --type ed25519")
        return 0
    for s in rows:
        fp = s.fingerprint or (f"({s.note})" if s.note else "(unknown)")
        pub = " .pub ✓" if s.has_public else ""
        out(f"  {s.path}  [{s.key_type}]  {fp}{pub}")
    return 0


def cmd_keys_pub(args, config: AppConfig, store: ProfileStore) -> int:
    passphrase = _prompt_passphrase() if args.prompt_passphrase else None
    text = keys_mod.public_key_text_for(Path(args.path), passphrase)
    if args.out:
        Path(args.out).expanduser().write_text(text + "\n", encoding="utf-8")
        out(f"✓ Public key written to {args.out}")
    else:
        out(text)
    return 0


def cmd_keys_import(args, config: AppConfig, store: ProfileStore) -> int:
    dest = Path(args.dest).expanduser() if args.dest else config.keys_dir / Path(args.source).name
    passphrase = _prompt_passphrase() if args.prompt_passphrase else None
    info = keys_mod.import_key(Path(args.source), dest, passphrase=passphrase, overwrite=args.overwrite)
    out(f"✓ Imported key -> {info.private_path} (mode 0600)")
    out(f"  Fingerprint: {info.fingerprint}")
    out(f"  Public key:  {info.public_key_text}")
    return 0


def cmd_keys_install_help(args, config: AppConfig, store: ProfileStore) -> int:
    passphrase = _prompt_passphrase() if args.prompt_passphrase else None
    text = keys_mod.public_key_text_for(Path(args.path), passphrase)
    out(keys_mod.install_instructions(text, args.user or "", args.host or ""))
    return 0


# ---------------------------------------------------------------------------
# SFTP
# ---------------------------------------------------------------------------

def cmd_sftp(args, config: AppConfig, store: ProfileStore) -> int:
    history = HistoryStore(config.history_file)
    profile, conn = open_connection(store, config, args.name, history, quiet=True)
    try:
        with conn.open_sftp() as sftp:
            action = args.sftp_action
            if action == "ls":
                path = args.path or "."
                for entry in sftp.list_dir(path):
                    when = entry.modified.strftime("%Y-%m-%d %H:%M") if entry.modified else "?"
                    out(f"  {entry.permissions} {entry.size_display():>10}  {when}  {entry.name}")
            elif action == "stat":
                e = sftp.stat(args.path)
                out(f"Path: {e.path}")
                out(f"Type: {'directory' if e.is_dir else 'file'}   Size: {e.size_display()}   Mode: {e.permissions}")
                if e.modified:
                    out(f"Modified: {e.modified.isoformat()}")
            elif action == "upload":
                last_pct = [-1]

                def show_progress(done: int, total: int) -> None:
                    if total and sys.stdout.isatty():
                        pct = done * 100 // total
                        if pct != last_pct[0]:
                            last_pct[0] = pct
                            out(f"\r  uploading… {pct}%")
                            sys.stdout.flush()

                remote = sftp.upload(Path(args.local), args.remote, progress=show_progress)
                out(f"✓ Uploaded {args.local} -> {remote}")
            elif action == "download":
                local = sftp.download(args.remote, Path(args.local))
                out(f"✓ Downloaded {args.remote} -> {local}")
            elif action == "mkdir":
                sftp.mkdir(args.path)
                out(f"✓ Created remote directory {args.path}")
            elif action == "rename":
                sftp.rename(args.old, args.new)
                out(f"✓ Renamed {args.old} -> {args.new}")
            elif action == "rm":
                if not args.yes and not _confirm(f"Delete remote {args.path}?"):
                    out("Aborted — nothing deleted.")
                    return 1
                sftp.delete(args.path, recursive=args.recursive)
                out(f"✓ Deleted remote {args.path}")
            else:  # pragma: no cover
                err(f"Unknown sftp action {action}")
                return 2
        return 0
    finally:
        _close_with_history(conn, history)


# ---------------------------------------------------------------------------
# Forwarding
# ---------------------------------------------------------------------------

def cmd_forward(args, config: AppConfig, store: ProfileStore) -> int:
    history = HistoryStore(config.history_file)
    profile, conn = open_connection(store, config, args.name, history, quiet=True)
    manager = ForwardingManager(conn)
    try:
        if args.forward_kind == "local":
            session = manager.start_local(
                bind_host=args.bind,
                bind_port=args.local_port,
                remote_host=args.remote_host,
                remote_port=args.remote_port,
            )
        else:
            session = manager.start_remote(
                remote_host=args.bind,
                remote_port=args.remote_port,
                local_host=args.local_host,
                local_port=args.local_port,
            )
        out(f"● Forwarding active: {session.describe()}  [id {session.id}]")
        out("Press Ctrl-C to stop this forwarding session safely.")
        try:
            manager.wait()
        except KeyboardInterrupt:
            out("\nStopping forwarding…")
        return 0
    finally:
        try:
            manager.stop_all()
        finally:
            _close_with_history(conn, history)


# ---------------------------------------------------------------------------
# Logs / config
# ---------------------------------------------------------------------------

def cmd_logs(args, config: AppConfig, store: ProfileStore) -> int:
    history = HistoryStore(config.history_file)
    if args.clear:
        if not args.yes and not _confirm("Clear all connection history?"):
            out("Aborted — history kept.")
            return 1
        count = history.clear()
        out(f"✓ Cleared {count} history entr{'y' if count == 1 else 'ies'}.")
        return 0
    entries = history.read(limit=args.limit, profile=args.profile)
    if not entries:
        out("No connection history recorded yet.")
        return 0
    for e in entries:
        extra = f"  {e.message}" if e.message else ""
        dur = f"  ({e.duration_s}s)" if e.duration_s is not None else ""
        out(f"  {e.timestamp}  {e.status:<10} {e.profile:<20} {e.username}@{e.host}:{e.port}{dur}{extra}")
    return 0


def cmd_config_show(args, config: AppConfig, store: ProfileStore) -> int:
    info = config.describe()
    for key, value in info.items():
        out(f"  {key:<22} {value}")
    settings = config.load_settings()
    if settings:
        out("  settings:             " + json.dumps(settings, sort_keys=True))
    return 0


def cmd_config_path(args, config: AppConfig, store: ProfileStore) -> int:
    out(str(config.root))
    return 0


def cmd_config_init(args, config: AppConfig, store: ProfileStore) -> int:
    config.ensure_dirs()
    out(f"✓ Everbloom SSH configuration initialised at {config.root}")
    out("  Existing profiles/known_hosts/history were preserved (never overwritten).")
    return 0


def cmd_config_set(args, config: AppConfig, store: ProfileStore) -> int:
    allowed = {"default_timeout", "default_keepalive"}
    if args.key not in allowed:
        err(f"Unknown setting {args.key!r}. Allowed: {sorted(allowed)}")
        return 2
    try:
        value = int(args.value)
    except ValueError:
        err("Value must be an integer (seconds).")
        return 2
    if value < 0 or (args.key == "default_timeout" and value <= 0):
        err("Value out of range.")
        return 2
    settings = config.load_settings()
    settings[args.key] = value
    config.save_settings(settings)
    out(f"✓ Set {args.key} = {value}")
    return 0


# ---------------------------------------------------------------------------
# TUI / GUI / default
# ---------------------------------------------------------------------------

def cmd_tui(args, config: AppConfig, store: ProfileStore) -> int:
    from everbloom_ssh.ui.tui import run_tui

    run_tui(config, store)
    return 0


def cmd_gui(args, config: AppConfig, store: ProfileStore) -> int:
    from everbloom_ssh.ui.gui import run_gui

    try:
        return run_gui(config, store)
    except RuntimeError as exc:  # PySide6 unavailable (e.g. Termux) — explain, exit 1
        err(str(exc))
        return 1


def cmd_version(args, config: AppConfig, store: ProfileStore) -> int:
    out(f"{APP_NAME} {__version__} — {EDITION} Edition")
    out(TAGLINE)
    return 0


def cmd_default(args, config: AppConfig, store: ProfileStore) -> int:
    """No subcommand: TUI on a real TTY, dashboard summary otherwise."""
    if sys.stdin.isatty() and sys.stdout.isatty():
        return cmd_tui(args, config, store)
    _header()
    profiles = store.list()
    out(f"  Profiles: {len(profiles)}")
    for p in profiles:
        out("  " + _profile_row(p))
    out("")
    out("  Commands: add · list · trust · connect · exec · keygen · sftp · forward · logs · config · tui · gui")
    out("  Run 'everbloom-ssh --help', or launch in a terminal for the White Lily TUI.")
    return 0


# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="everbloom-ssh",
        description=f"{APP_NAME} — {EDITION} Edition. {MOTTO}",
    )
    parser.add_argument("--version", action="store_true", help="print version and exit")
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("add", help="add a server profile")
    p.add_argument("name")
    p.add_argument("--host", required=True)
    p.add_argument("--user", dest="user", default=None, help="username (default: current user)")
    p.add_argument("--port", type=int, default=22)
    p.add_argument("--auth", choices=["key", "password", "agent"], default="key")
    p.add_argument("--key", dest="key", default=None, help="private key path (auth=key)")
    p.add_argument("--timeout", type=int, default=15)
    p.add_argument("--keepalive", type=int, default=30)
    p.add_argument("--description", default="")
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("list", help="list server profiles")
    p.add_argument("--json", action="store_true", help="machine-readable JSON output")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("show", help="show one profile")
    p.add_argument("name")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("edit", help="edit a profile")
    p.add_argument("name")
    p.add_argument("--host")
    p.add_argument("--port", type=int)
    p.add_argument("--user")
    p.add_argument("--auth", choices=["key", "password", "agent"])
    p.add_argument("--key", dest="key")
    p.add_argument("--timeout", type=int)
    p.add_argument("--keepalive", type=int)
    p.add_argument("--description")
    p.set_defaults(func=cmd_edit)

    p = sub.add_parser("remove", help="remove a profile")
    p.add_argument("name")
    p.add_argument("-y", "--yes", action="store_true")
    p.set_defaults(func=cmd_remove)

    p = sub.add_parser("trust", help="verify + explicitly trust a host key")
    p.add_argument("name")
    p.add_argument("--fingerprint", default=None, help="expected SHA256 fingerprint (scripting)")
    p.add_argument("--yes", action="store_true", help="requires --fingerprint")
    p.set_defaults(func=cmd_trust)

    p = sub.add_parser("verify", help="check a host key against known_hosts (no login)")
    p.add_argument("name")
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("connect", help="connect (interactive shell by default)")
    p.add_argument("name")
    p.add_argument("--command", "-c", default=None, help="run one command and exit")
    p.add_argument("--shell", action="store_true", help="interactive shell (default on a TTY)")
    p.set_defaults(func=cmd_connect)

    p = sub.add_parser("exec", help="run a command and exit with its status")
    p.add_argument("name")
    p.add_argument("command", nargs="+")
    p.set_defaults(func=cmd_exec)

    p = sub.add_parser("keygen", help="generate an Ed25519/RSA key pair")
    p.add_argument("--type", dest="type", choices=["ed25519", "rsa"], default="ed25519")
    p.add_argument("--out", default=None, help="private key path (default: <config>/keys/id_everbloom_<type>)")
    p.add_argument("--bits", type=int, default=3072, help="RSA key size (default 3072)")
    p.add_argument("--comment", default="")
    p.add_argument("--passphrase", action="store_true", help="prompt for a key passphrase")
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=cmd_keygen)

    p = sub.add_parser("keys", help="SSH key management")
    ksub = p.add_subparsers(dest="keys_action", required=True)
    q = ksub.add_parser("list", help="list keys in config dir and ~/.ssh")
    q.set_defaults(func=cmd_keys_list)
    q = ksub.add_parser("pub", help="print/export a public key")
    q.add_argument("path")
    q.add_argument("--out", default=None)
    q.add_argument("--prompt-passphrase", action="store_true")
    q.set_defaults(func=cmd_keys_pub)
    q = ksub.add_parser("import", help="import an existing private key")
    q.add_argument("source")
    q.add_argument("--dest", default=None)
    q.add_argument("--overwrite", action="store_true")
    q.add_argument("--prompt-passphrase", action="store_true")
    q.set_defaults(func=cmd_keys_import)
    q = ksub.add_parser("install-help", help="explain how to install a public key")
    q.add_argument("path")
    q.add_argument("--user", default="")
    q.add_argument("--host", default="")
    q.add_argument("--prompt-passphrase", action="store_true")
    q.set_defaults(func=cmd_keys_install_help)

    p = sub.add_parser("sftp", help="SFTP operations against a profile")
    p.add_argument("name")
    ssub = p.add_subparsers(dest="sftp_action", required=True)
    q = ssub.add_parser("ls"); q.add_argument("path", nargs="?", default=".")
    q = ssub.add_parser("stat"); q.add_argument("path")
    q = ssub.add_parser("upload"); q.add_argument("local"); q.add_argument("remote")
    q = ssub.add_parser("download"); q.add_argument("remote"); q.add_argument("local")
    q = ssub.add_parser("mkdir"); q.add_argument("path")
    q = ssub.add_parser("rename"); q.add_argument("old"); q.add_argument("new")
    q = ssub.add_parser("rm"); q.add_argument("path")
    q.add_argument("--recursive", action="store_true")
    q.add_argument("-y", "--yes", action="store_true")
    p.set_defaults(func=cmd_sftp)

    p = sub.add_parser("forward", help="port forwarding (runs until Ctrl-C)")
    p.add_argument("name")
    fsub = p.add_subparsers(dest="forward_kind", required=True)
    q = fsub.add_parser("local", help="local forwarding (-L semantics)")
    q.add_argument("--bind", default="127.0.0.1")
    q.add_argument("--local-port", type=int, required=True)
    q.add_argument("--remote-host", default="127.0.0.1")
    q.add_argument("--remote-port", type=int, required=True)
    q = fsub.add_parser("remote", help="remote forwarding (-R semantics)")
    q.add_argument("--bind", default="127.0.0.1", help="remote bind host")
    q.add_argument("--remote-port", type=int, required=True)
    q.add_argument("--local-host", default="127.0.0.1")
    q.add_argument("--local-port", type=int, required=True)
    p.set_defaults(func=cmd_forward)

    p = sub.add_parser("logs", help="connection history")
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--profile", default=None)
    p.add_argument("--clear", action="store_true")
    p.add_argument("-y", "--yes", action="store_true")
    p.set_defaults(func=cmd_logs)

    p = sub.add_parser("config", help="configuration")
    csub = p.add_subparsers(dest="config_action", required=True)
    q = csub.add_parser("show"); q.set_defaults(func=cmd_config_show)
    q = csub.add_parser("path"); q.set_defaults(func=cmd_config_path)
    q = csub.add_parser("init"); q.set_defaults(func=cmd_config_init)
    q = csub.add_parser("set"); q.add_argument("key"); q.add_argument("value"); q.set_defaults(func=cmd_config_set)

    p = sub.add_parser("tui", help="launch the White Lily Textual TUI")
    p.set_defaults(func=cmd_tui)

    p = sub.add_parser("gui", help="launch the PySide6 desktop GUI (Linux only)")
    p.set_defaults(func=cmd_gui)

    p = sub.add_parser("version", help="print version")
    p.set_defaults(func=cmd_version)

    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point. Returns a process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if getattr(args, "version", False):
        out(f"{APP_NAME} {__version__} — {EDITION} Edition")
        return 0
    config = AppConfig.load()
    store = ProfileStore(config=config)
    func = getattr(args, "func", cmd_default)
    try:
        return func(args, config, store)
    except UnknownHostKeyError as exc:
        err(str(exc))
        return 1
    except ChangedHostKeyError as exc:
        err(str(exc))
        return 1
    except EverbloomSSHError as exc:
        err(str(exc))
        return 1
    except KeyboardInterrupt:
        err("Interrupted.")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
