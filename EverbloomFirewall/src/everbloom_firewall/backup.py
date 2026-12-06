"""Safe backup and restore for CRU Guard configuration.

Every policy change is preceded by a timestamped backup so an operator can
always return to the previous state. Backups contain only CRU Guard's own
configuration and the service configuration snippets it manages — never
credentials, tokens or private keys.
"""

from __future__ import annotations

import json
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from .paths import DIR_MODE, FILE_MODE, Paths

BACKUP_PREFIX = "backup-"
MANIFEST_NAME = "manifest.json"


class BackupError(RuntimeError):
    """Raised when a backup or restore operation fails."""


def timestamp_slug(moment: datetime | None = None) -> str:
    stamp = (moment or datetime.now().astimezone()).strftime("%Y%m%d-%H%M%S")
    return f"{BACKUP_PREFIX}{stamp}"


def unique_backup_dir(backups_dir: Path) -> Path:
    """Return a backup directory path that does not exist yet.

    Two backups created within the same second would otherwise collide, so
    a numeric suffix is appended until the path is free.
    """
    candidate = backups_dir / timestamp_slug()
    counter = 2
    while candidate.exists():
        candidate = backups_dir / f"{timestamp_slug()}-{counter}"
        counter += 1
    return candidate


class BackupManager:
    """Creates, lists and restores CRU Guard backups."""

    def __init__(self, paths: Paths):
        self.paths = paths

    # -- creation -----------------------------------------------------------
    def create(self, label: str = "manual", dry_run: bool = False) -> Path | None:
        """Create a timestamped backup of the current configuration."""
        self.paths.ensure_dirs()
        target = unique_backup_dir(self.paths.backups_dir)
        if dry_run:
            return target
        target.mkdir(parents=True, exist_ok=False)
        try:
            os.chmod(target, DIR_MODE)
        except OSError:
            pass

        copied: list[str] = []
        for source in (self.paths.config_file, self.paths.rules_file, self.paths.state_file):
            if source.is_file():
                shutil.copy2(source, target / source.name)
                copied.append(source.name)

        # Service configuration snapshots that CRU Guard is allowed to manage.
        for name, adapter_snapshot in self._service_snapshots().items():
            (target / "services").mkdir(exist_ok=True)
            path = target / "services" / name
            path.write_text(adapter_snapshot, encoding="utf-8")
            try:
                os.chmod(path, FILE_MODE)
            except OSError:
                pass
            copied.append(f"services/{name}")

        manifest = {
            "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "label": label,
            "files": copied,
            "tool": "Everbloom Firewall / CRU Guard",
        }
        manifest_path = target / MANIFEST_NAME
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        try:
            os.chmod(manifest_path, FILE_MODE)
        except OSError:
            pass
        return target

    def _service_snapshots(self) -> dict[str, str]:
        """Snapshot the service config files CRU Guard may rewrite."""
        from .services import GiteaAdapter, SshdAdapter

        snapshots: dict[str, str] = {}
        gitea = GiteaAdapter()
        for candidate in gitea._config_candidates():
            if candidate.is_file():
                try:
                    snapshots["gitea-app.ini"] = candidate.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    pass
                break
        sshd = SshdAdapter()
        sshd_config = sshd._config_path()
        if sshd_config and sshd_config.is_file():
            try:
                snapshots["sshd_config"] = sshd_config.read_text(encoding="utf-8", errors="replace")
            except OSError:
                pass
        return snapshots

    # -- listing ------------------------------------------------------------
    def list_backups(self) -> list[dict[str, Any]]:
        """Return backups, newest first."""
        if not self.paths.backups_dir.is_dir():
            return []
        entries = []
        for directory in sorted(self.paths.backups_dir.iterdir(), reverse=True):
            if not directory.is_dir() or not directory.name.startswith(BACKUP_PREFIX):
                continue
            manifest_path = directory / MANIFEST_NAME
            manifest: dict[str, Any] = {}
            if manifest_path.is_file():
                try:
                    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    manifest = {}
            entries.append(
                {
                    "id": directory.name,
                    "path": str(directory),
                    "created_at": manifest.get("created_at", ""),
                    "label": manifest.get("label", ""),
                    "files": manifest.get("files", []),
                }
            )
        return entries

    # -- restore ------------------------------------------------------------
    def restore(self, backup_id: str, dry_run: bool = False) -> dict[str, Any]:
        """Restore a backup over the live configuration."""
        if not backup_id.startswith(BACKUP_PREFIX) or "/" in backup_id or ".." in backup_id:
            raise BackupError(f"invalid backup id {backup_id!r}")
        source = self.paths.backups_dir / backup_id
        if not source.is_dir():
            raise BackupError(f"backup {backup_id!r} was not found")
        if dry_run:
            return {
                "restored": [],
                "backup": backup_id,
                "dry_run": True,
            }

        # Safety net: back up the current state before overwriting it.
        self.create(label=f"pre-restore-{backup_id}")

        restored: list[str] = []
        for name in ("config.json", "rules.json", "state.json"):
            candidate = source / name
            if candidate.is_file():
                shutil.copy2(candidate, self.paths.home / name)
                try:
                    os.chmod(self.paths.home / name, FILE_MODE)
                except OSError:
                    pass
                restored.append(name)

        services_dir = source / "services"
        if services_dir.is_dir():
            from .services import GiteaAdapter, SshdAdapter

            gitea_config = GiteaAdapter()._config_path()
            sshd_config = SshdAdapter()._config_path()
            mapping = {
                "gitea-app.ini": gitea_config,
                "sshd_config": sshd_config,
            }
            for name, target in mapping.items():
                candidate = services_dir / name
                if candidate.is_file() and target is not None:
                    shutil.copy2(candidate, target)
                    restored.append(f"services/{name}")

        return {"restored": restored, "backup": backup_id, "dry_run": False}
