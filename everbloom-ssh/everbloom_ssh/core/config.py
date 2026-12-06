"""Configuration locations, permissions and atomic JSON storage.

Security rules enforced here:

* The configuration directory is created with mode ``0700``.
* Every file we own (profiles, known_hosts, history, settings) is
  written with mode ``0600`` via an atomic temp-file + ``os.replace``.
* No secret is ever written by this module — passwords and key
  passphrases live only in memory for the duration of one connection.
"""

from __future__ import annotations

import json
import os
import stat
from dataclasses import asdict, dataclass, field
from pathlib import Path

from everbloom_ssh.core.errors import ConfigurationError

ENV_HOME = "EVERBLOOM_SSH_HOME"


def default_config_dir() -> Path:
    """Resolve the Everbloom SSH configuration directory.

    Order: ``$EVERBLOOM_SSH_HOME`` → ``$XDG_CONFIG_HOME/everbloom-ssh``
    → ``~/.config/everbloom-ssh``. On Termux ``~/.config`` is fully
    supported, so this needs no Android-specific special casing.
    """
    override = os.environ.get(ENV_HOME)
    if override:
        return Path(override).expanduser()
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / "everbloom-ssh"
    return Path.home() / ".config" / "everbloom-ssh"


def ensure_private_dir(path: Path) -> Path:
    """Create *path* (and parents) with mode 0700; tighten if looser."""
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        current = stat.S_IMODE(path.stat().st_mode)
        if current & 0o077:  # any group/other access -> tighten
            os.chmod(path, 0o700)
    except OSError:
        pass  # best effort on filesystems without POSIX modes
    return path


def ensure_private_file(path: Path, mode: int = 0o600) -> Path:
    """Create an empty file with restrictive mode if it is missing."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
        os.close(fd)
    else:
        try:
            os.chmod(path, mode)
        except OSError:
            pass
    return path


def atomic_write_json(path: Path, data: object) -> None:
    """Write *data* as JSON atomically with mode 0600."""
    ensure_private_dir(path.parent)
    tmp = path.with_suffix(path.suffix + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, sort_keys=True)
            fh.write("\n")
    except BaseException:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def read_json(path: Path, default: object) -> object:
    """Read JSON from *path*, returning *default* when absent."""
    if not path.exists():
        return default
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigurationError(f"Cannot read {path}: {exc}") from exc
    if not text.strip():
        return default
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ConfigurationError(f"Corrupt JSON in {path}: {exc}") from exc


@dataclass
class AppConfig:
    """Paths and non-secret settings for one Everbloom SSH install."""

    root: Path = field(default_factory=default_config_dir)
    default_timeout: int = 15
    default_keepalive: int = 30

    # -- computed locations -------------------------------------------
    @property
    def profiles_file(self) -> Path:
        return self.root / "profiles.json"

    @property
    def known_hosts_file(self) -> Path:
        return self.root / "known_hosts"

    @property
    def history_file(self) -> Path:
        return self.root / "history.jsonl"

    @property
    def settings_file(self) -> Path:
        return self.root / "settings.json"

    @property
    def keys_dir(self) -> Path:
        return self.root / "keys"

    @property
    def log_file(self) -> Path:
        return self.root / "everbloom-ssh.log"

    # -- lifecycle ------------------------------------------------------
    def ensure_dirs(self) -> None:
        """Create the config directory tree with restrictive modes.

        Never overwrites existing files: profiles/known_hosts/history
        are created empty only when missing.
        """
        ensure_private_dir(self.root)
        ensure_private_dir(self.keys_dir)
        ensure_private_file(self.known_hosts_file)

    def load_settings(self) -> dict:
        """Load settings.json (non-secret key/values only)."""
        data = read_json(self.settings_file, {})
        if not isinstance(data, dict):
            raise ConfigurationError(f"{self.settings_file} must contain a JSON object")
        return data

    def save_settings(self, settings: dict) -> None:
        atomic_write_json(self.settings_file, settings)

    def describe(self) -> dict:
        """Human-readable summary safe to print (contains no secrets)."""
        return {
            "config_dir": str(self.root),
            "profiles_file": str(self.profiles_file),
            "known_hosts_file": str(self.known_hosts_file),
            "history_file": str(self.history_file),
            "settings_file": str(self.settings_file),
            "keys_dir": str(self.keys_dir),
            "default_timeout": self.default_timeout,
            "default_keepalive": self.default_keepalive,
        }

    def to_dict(self) -> dict:
        data = asdict(self)
        data["root"] = str(self.root)
        return data

    @classmethod
    def load(cls, root: Path | None = None) -> "AppConfig":
        """AppConfig with settings.json overrides applied (no secrets in settings)."""
        cfg = cls(root=root or default_config_dir())
        try:
            settings = cfg.load_settings()
        except ConfigurationError:
            settings = {}
        if "default_timeout" in settings:
            cfg.default_timeout = int(settings["default_timeout"])
        if "default_keepalive" in settings:
            cfg.default_keepalive = int(settings["default_keepalive"])
        return cfg

    @classmethod
    def from_dict(cls, data: dict) -> "AppConfig":
        cfg = cls(root=Path(data.get("root", str(default_config_dir()))))
        cfg.default_timeout = int(data.get("default_timeout", 15))
        cfg.default_keepalive = int(data.get("default_keepalive", 30))
        return cfg
