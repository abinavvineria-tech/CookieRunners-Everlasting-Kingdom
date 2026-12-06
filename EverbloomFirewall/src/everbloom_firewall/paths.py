"""Filesystem layout for Everbloom Firewall.

All mutable runtime state lives under ``~/.everbloom/firewall/`` unless the
``EVERBLOOM_FIREWALL_HOME`` environment variable points somewhere else
(the test-suite relies on that override so it never touches real state).

Nothing in this module ever deletes or overwrites user data on import;
directories are created lazily and with restrictive permissions.
"""

from __future__ import annotations

import os
from pathlib import Path

APP_DIR_NAME = ".everbloom"
FIREWALL_DIR_NAME = "firewall"
HOME_ENV_VAR = "EVERBLOOM_FIREWALL_HOME"

DIR_MODE = 0o700
FILE_MODE = 0o600


def default_home() -> Path:
    """Return the directory that holds CRU Guard runtime state."""
    override = os.environ.get(HOME_ENV_VAR)
    if override:
        return Path(override).expanduser()
    return Path.home() / APP_DIR_NAME / FIREWALL_DIR_NAME


class Paths:
    """Resolved locations of every file CRU Guard reads or writes."""

    def __init__(self, home: Path | str | None = None):
        self.home = Path(home).expanduser() if home else default_home()

    # -- directories --------------------------------------------------------
    @property
    def logs_dir(self) -> Path:
        return self.home / "logs"

    @property
    def backups_dir(self) -> Path:
        return self.home / "backups"

    @property
    def services_dir(self) -> Path:
        return self.home / "services"

    @property
    def wrappers_dir(self) -> Path:
        return self.home / "wrappers"

    # -- files --------------------------------------------------------------
    @property
    def config_file(self) -> Path:
        return self.home / "config.json"

    @property
    def rules_file(self) -> Path:
        return self.home / "rules.json"

    @property
    def state_file(self) -> Path:
        return self.home / "state.json"

    @property
    def profiles_dir(self) -> Path:
        return self.home / "profiles"

    # -- helpers ------------------------------------------------------------
    def ensure_dirs(self) -> None:
        """Create the runtime directories with owner-only permissions."""
        for directory in (
            self.home,
            self.logs_dir,
            self.backups_dir,
            self.services_dir,
            self.wrappers_dir,
            self.profiles_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)
            try:
                os.chmod(directory, DIR_MODE)
            except OSError:
                pass

    def audit_log_for(self, timestamp) -> Path:
        """Return the timestamped audit log path for a given datetime."""
        return self.logs_dir / f"audit-{timestamp:%Y-%m-%d}.jsonl"

    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return f"Paths(home={self.home})"
