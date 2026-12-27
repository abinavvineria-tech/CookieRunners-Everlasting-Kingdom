#!/usr/bin/env python3
"""Oh My CookieRunners (OMCR) — universal configuration manager.

CLI commands:

  omcr install [everbloom]           Install OMCR (default profile: Everbloom)
  omcr profile list                  List available profiles
  omcr profile switch <name>         Switch active profile
  omcr plugin list                   List plugins (marketplace + installed)
  omcr plugin install <name>         Install a plugin
  omcr plugin remove <name>          Remove a plugin
  omcr theme list                    List available themes
  omcr theme set <name>              Set active theme
  omcr backup create                 Back up configs before changes
  omcr backup list                   List backups
  omcr restore <dir>                 Restore a backup
  omcr doctor                        Validate config + adapters + profiles
  omcr update                        Check/apply safe updates

Global flags: --dry-run --approve --profile <name>
Motto: One Run. One Dream. One United.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

# Allow running both as `python3 omcr.py` and `python3 -m omcr` from the
# project root or from anywhere on PATH.
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from core.backup_manager import BackupManager  # noqa: E402
from core.config_manager import ConfigManager  # noqa: E402
from core.installer import OmcrInstaller  # noqa: E402
from core.plugin_manager import PluginManager  # noqa: E402
from core.profile_manager import ProfileManager  # noqa: E402
from core.ui import ui  # noqa: E402

# Adapters
from adapters.hermes.hermes import HermesAdapter  # noqa: E402
from adapters.neovim.neovim import NeovimAdapter  # noqa: E402
from adapters.opencode.opencode import OpencodeAdapter  # noqa: E402
from adapters.pi.pi import PiAdapter  # noqa: E402
from adapters.xonsh.xonsh import XonshAdapter  # noqa: E402
from adapters.zsh.zsh import ZshAdapter  # noqa: E402

ADAPTER_FACTORIES = {
    "hermes": HermesAdapter,
    "pi": PiAdapter,
    "opencode": OpencodeAdapter,
    "xonsh": XonshAdapter,
    "neovim": NeovimAdapter,
    "zsh": ZshAdapter,
}

THEMES_DIR = HERE / "themes"


def build_context(dry_run: bool, approve: bool):
    config = ConfigManager()
    config.load()
    backup = BackupManager()
    profile_manager = ProfileManager(config=config, backup=backup)
    plugin_manager = PluginManager(config=config, backup=backup)
    adapters = {name: factory(backup=backup, dry_run=dry_run) for name, factory in ADAPTER_FACTORIES.items()}
    return config, backup, profile_manager, plugin_manager, adapters


def _flags(args) -> tuple[bool, bool]:
    """Read safety flags defensively (not every subparser defines them)."""
    return bool(getattr(args, "dry_run", False)), bool(getattr(args, "approve", False))


# --------------------------------------------------------------------------- commands
def cmd_install(args) -> int:
    config, backup, profile_manager, plugin_manager, adapters = build_context(args.dry_run, args.approve)
    installer = OmcrInstaller(dry_run=args.dry_run)
    profile = args.profile or "everbloom"
    if profile != "everbloom":
        ui.warn(f"Install flag: installing with profile '{profile}' (default is everbloom).")
    ok = installer.install(approve_overwrite=args.approve)
    return 0 if ok else 1


def cmd_profile_list(args) -> int:
    config, backup, profile_manager, plugin_manager, adapters = build_context(args.dry_run, args.approve)
    profiles = profile_manager.list_profiles()
    current = profile_manager.current()
    ui.header("OMCR Profiles", "Active profile shown with ●")
    rows = [[("● " if p == current else "") + p, "default" if p == config.get("default_profile") else ""] for p in profiles]
    ui.table(["Profile", "Role"], rows, title="Available profiles")
    return 0


def cmd_profile_switch(args) -> int:
    config, backup, profile_manager, plugin_manager, adapters = build_context(args.dry_run, args.approve)
    ok = profile_manager.switch(args.name, dry_run=args.dry_run, approve_overwrite=args.approve)
    return 0 if ok else 1


def cmd_plugin_list(args) -> int:
    config, backup, profile_manager, plugin_manager, adapters = build_context(args.dry_run, args.approve)
    plugins = plugin_manager.list_plugins(installed_only=args.installed)
    ui.header("OMCR Plugins", "Marketplace + install status")
    rows = [
        [
            ("✓ " if p["installed"] else "  ") + p["name"],
            p["version"],
            p["description"],
        ]
        for p in plugins
    ]
    ui.table(["Plugin", "Version", "Description"], rows, title="Plugins")
    return 0


def cmd_plugin_install(args) -> int:
    config, backup, profile_manager, plugin_manager, adapters = build_context(args.dry_run, args.approve)
    ok = plugin_manager.install(args.name, dry_run=args.dry_run, approve_overwrite=args.approve)
    return 0 if ok else 1


def cmd_plugin_remove(args) -> int:
    config, backup, profile_manager, plugin_manager, adapters = build_context(args.dry_run, args.approve)
    ok = plugin_manager.remove(args.name, dry_run=args.dry_run, approve_overwrite=args.approve)
    return 0 if ok else 1


def cmd_theme_list(args) -> int:
    config, backup, profile_manager, plugin_manager, adapters = build_context(args.dry_run, args.approve)
    ui.header("OMCR Themes", "Everbloom visual identity")
    active = config.get("theme", "everbloom")
    themes = []
    if THEMES_DIR.is_dir():
        for t in sorted(THEMES_DIR.iterdir()):
            if t.is_dir():
                themes.append(t.name)
    if not themes:
        themes = ["everbloom"]
    rows = [[t, ("● active" if t == active else "")] for t in themes]
    ui.table(["Theme", "Status"], rows, title="Available themes")
    return 0


def cmd_theme_set(args) -> int:
    config, backup, profile_manager, plugin_manager, adapters = build_context(args.dry_run, args.approve)
    theme = args.name
    if args.dry_run:
        ui.info(f"[dry-run] would set theme to '{theme}'")
        return 0
    # Validate theme exists.
    if not (THEMES_DIR / theme).is_dir() and theme != "everbloom":
        ui.error(f"Theme not found: {theme}")
        return 1
    config.set("theme", theme)
    config.save()
    ui.success(f"Theme set to '{theme}'")
    # Notify adapters (read-only: they record intent; per-adapter apply needs --approve).
    for name, adapter in adapters.items():
        if adapter.detect():
            ui.info(f"Adapter '{name}' aware of theme '{theme}' (use adapter-specific apply to enact).")
    return 0


def cmd_backup_create(args) -> int:
    config, backup, profile_manager, plugin_manager, adapters = build_context(args.dry_run, args.approve)
    label = args.label or "omcr"
    sources = [config.config_file]
    # Also back up detected tool configs so a restore is meaningful.
    for adapter in adapters.values():
        if adapter.detect():
            if hasattr(adapter, "config_file") and adapter.config_file.exists():
                sources.append(adapter.config_file)
    backup.create_backup(sources, label=label, dry_run=args.dry_run)
    return 0


def cmd_backup_list(args) -> int:
    config, backup, profile_manager, plugin_manager, adapters = build_context(args.dry_run, args.approve)
    backs = backup.list_backups()
    ui.header("OMCR Backups", "Timestamped, never auto-deleted")
    if not backs:
        ui.info("No backups found.")
        return 0
    rows = []
    for b in backs:
        meta = backup.describe(b)
        rows.append([b.name, meta.get("label", "-"), meta.get("created_at", "-")])
    ui.table(["Backup", "Label", "Created"], rows, title="Backups")
    return 0


def cmd_restore(args) -> int:
    config, backup, profile_manager, plugin_manager, adapters = build_context(args.dry_run, args.approve)
    backup_dir = Path(args.dir)
    if not backup_dir.exists():
        ui.error(f"Backup not found: {backup_dir}")
        return 1
    ok = backup.restore(backup_dir, dry_run=args.dry_run)
    return 0 if ok else 1


def cmd_doctor(args) -> int:
    config, backup, profile_manager, plugin_manager, adapters = build_context(args.dry_run, args.approve)
    ui.header("OMCR Doctor", "Configuration health check")
    problems = 0

    # Config validation.
    ui.rule("OMCR config")
    cfg_problems = config.validate()
    if cfg_problems:
        problems += len(cfg_problems)
        for p in cfg_problems:
            ui.error(f"config: {p}")
    else:
        ui.success("OMCR config valid")

    # Profiles.
    ui.rule("Profiles")
    profiles = profile_manager.list_profiles()
    current = profile_manager.current()
    ui.info(f"Profiles: {', '.join(profiles) if profiles else '(none)'}")
    ui.info(f"Active profile: {current}")
    if current not in profiles:
        problems += 1
        ui.error(f"Active profile '{current}' not installed")

    # Plugins.
    ui.rule("Plugins")
    plugins = plugin_manager.list_plugins()
    installed = [p for p in plugins if p["installed"]]
    ui.info(f"{len(installed)}/{len(plugins)} plugin(s) installed")
    for p in plugins:
        mark = "✓" if p["installed"] else " "
        ui.info(f"  [{mark}] {p['name']} v{p['version']} — {p['description']}")

    # Adapters.
    ui.rule("Adapters")
    for name, adapter in adapters.items():
        det = adapter.detect()
        vprob = adapter.validate() if det else ["not detected"]
        if det:
            ui.success(f"Adapter '{name}' detected")
        else:
            ui.info(f"Adapter '{name}' not detected (optional)")
        for p in vprob:
            if p != "not detected":
                problems += 1
                ui.error(f"adapter {name}: {p}")

    ui.rule("Summary")
    if problems:
        ui.error(f"{problems} problem(s) found.")
        return 1
    ui.success("All checks passed — Everbloom Kingdom is healthy. 🌸🍪")
    return 0


def cmd_update(args) -> int:
    config, backup, profile_manager, plugin_manager, adapters = build_context(args.dry_run, args.approve)
    ui.header("OMCR Update", "Safe marketplace updates")
    if args.dry_run:
        ui.warn("DRY-RUN MODE: no plugins will be reinstalled.")
    registry = plugin_manager.load_marketplace()
    for name in list(config.get("installed_plugins", [])):
        if name in registry:
            ui.info(f"Installed plugin '{name}' — marketplace source present. Re-install would refresh files.")
            if not args.dry_run:
                # Re-install is safe: it copies over and runs install hook.
                plugin_manager.install(name, dry_run=False, approve_overwrite=args.approve)
    ui.success("Update check complete.")
    return 0


# --------------------------------------------------------------------------- argparse
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omcr",
        description="Oh My CookieRunners — universal configuration manager for Cookie Runners.",
        epilog="Motto: One Run. One Dream. One United. 🌸🍪",
    )
    # Safety flags live on each subparser so they work naturally after the
    # command (omcr install everbloom --dry-run --approve). They are deliberately
    # NOT on the top parser to avoid argparse dest-overwrite conflicts.

    sub = parser.add_subparsers(dest="command", help="Command to run")

    def add_safety_flags(p):
        p.add_argument("--dry-run", action="store_true", help="Do not write anything; show what would happen.")
        p.add_argument("--approve", action="store_true", help="Approve overwrites / config writes.")

    p_install = sub.add_parser("install", help="Install OMCR with the default (Everbloom) profile.")
    p_install.add_argument("profile", nargs="?", default="everbloom", help="Profile to install (default: everbloom).")
    add_safety_flags(p_install)
    p_install.set_defaults(func=cmd_install)

    p_profile = sub.add_parser("profile", help="Profile management.")
    p_profile_sub = p_profile.add_subparsers(dest="action")
    p_profile_list = p_profile_sub.add_parser("list", help="List profiles.")
    add_safety_flags(p_profile_list)
    p_profile_list.set_defaults(func=cmd_profile_list)
    p_profile_switch = p_profile_sub.add_parser("switch", help="Switch active profile.")
    p_profile_switch.add_argument("name", help="Profile name to switch to.")
    add_safety_flags(p_profile_switch)
    p_profile_switch.set_defaults(func=cmd_profile_switch)

    p_plugin = sub.add_parser("plugin", help="Plugin management.")
    p_plugin_sub = p_plugin.add_subparsers(dest="action")
    p_plugin_list = p_plugin_sub.add_parser("list", help="List plugins.")
    p_plugin_list.add_argument("--installed", action="store_true", help="Show only installed plugins.")
    add_safety_flags(p_plugin_list)
    p_plugin_list.set_defaults(func=cmd_plugin_list)
    p_plugin_install = p_plugin_sub.add_parser("install", help="Install a plugin.")
    p_plugin_install.add_argument("name", help="Plugin name from the marketplace.")
    add_safety_flags(p_plugin_install)
    p_plugin_install.set_defaults(func=cmd_plugin_install)
    p_plugin_remove = p_plugin_sub.add_parser("remove", help="Remove a plugin.")
    p_plugin_remove.add_argument("name", help="Plugin name to remove.")
    add_safety_flags(p_plugin_remove)
    p_plugin_remove.set_defaults(func=cmd_plugin_remove)

    p_theme = sub.add_parser("theme", help="Theme management.")
    p_theme_sub = p_theme.add_subparsers(dest="action")
    p_theme_list = p_theme_sub.add_parser("list", help="List themes.")
    add_safety_flags(p_theme_list)
    p_theme_list.set_defaults(func=cmd_theme_list)
    p_theme_set = p_theme_sub.add_parser("set", help="Set active theme.")
    p_theme_set.add_argument("name", help="Theme name.")
    add_safety_flags(p_theme_set)
    p_theme_set.set_defaults(func=cmd_theme_set)

    p_backup = sub.add_parser("backup", help="Backup management.")
    p_backup_sub = p_backup.add_subparsers(dest="action")
    p_backup_create = p_backup_sub.add_parser("create", help="Create a backup.")
    p_backup_create.add_argument("--label", default="omcr", help="Backup label.")
    add_safety_flags(p_backup_create)
    p_backup_create.set_defaults(func=cmd_backup_create)
    p_backup_list = p_backup_sub.add_parser("list", help="List backups.")
    add_safety_flags(p_backup_list)
    p_backup_list.set_defaults(func=cmd_backup_list)

    p_restore = sub.add_parser("restore", help="Restore a backup.")
    p_restore.add_argument("dir", help="Backup directory to restore.")
    add_safety_flags(p_restore)
    p_restore.set_defaults(func=cmd_restore)

    p_doctor = sub.add_parser("doctor", help="Run configuration health check.")
    add_safety_flags(p_doctor)
    p_doctor.set_defaults(func=cmd_doctor)

    p_update = sub.add_parser("update", help="Check/apply safe updates.")
    add_safety_flags(p_update)
    p_update.set_defaults(func=cmd_update)

    return parser


def main(argv: list[str] | None = None) -> int:
    ui.header("Oh My CookieRunners", "Universal configuration manager for Cookie Runners")
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help()
        return 0
    try:
        return args.func(args)
    except KeyboardInterrupt:
        ui.warn("Interrupted by user.")
        return 130
    except Exception as exc:  # pragma: no cover - top-level safety net.
        ui.error(f"Unexpected error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
