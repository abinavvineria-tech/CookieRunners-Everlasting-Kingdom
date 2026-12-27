"""Backup manager for Oh My CookieRunners.

Every modification is preceded by a timestamped backup stored under
~/.omcr/backups/. Originals are never deleted or overwritten by OMCR.

Each backup record:
  backups/<label>-<timestamp>/
    meta.json        # what was backed up, when, dry_run flag
    <mirrored source path relative to HOME>/...
"""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path
from typing import Iterable, Optional

from core.ui import ui

HOME = Path.home()
BACKUP_ROOT = HOME / ".omcr" / "backups"


class BackupManager:
    """Create and restore timestamped backups of files and directories."""

    def __init__(self, backup_root: Optional[Path] = None) -> None:
        self.backup_root = backup_root or BACKUP_ROOT
        self.backup_root.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ create
    def create_backup(self, sources: Iterable[Path | str], label: str = "omcr", dry_run: bool = False) -> Optional[Path]:
        """Back up `sources` into a timestamped folder. Returns the backup dir (None if dry_run)."""
        sources = [Path(s) for s in sources]
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        backup_dir = self.backup_root / f"{label}-{stamp}"

        if dry_run:
            ui.info(f"[dry-run] would back up {len(sources)} item(s) to {backup_dir}")
            for s in sources:
                if s.exists():
                    ui.info(f"[dry-run]   {s}")
                else:
                    ui.warn(f"[dry-run]   {s} (does not exist, would skip)")
            return None

        backup_dir.mkdir(parents=True, exist_ok=True)
        meta = {"label": label, "created_at": stamp, "items": []}

        for source in sources:
            entry = {"source": str(source), "exists": source.exists()}
            if not source.exists():
                ui.warn(f"Backup skip (missing): {source}")
                meta["items"].append(entry)
                continue
            # Mirror the path relative to HOME so restores land in the right place.
            try:
                rel = source.resolve().relative_to(HOME.resolve())
            except ValueError:
                rel = Path(source.name)
            dest = backup_dir / rel
            if source.is_dir():
                shutil.copytree(source, dest, dirs_exist_ok=True)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, dest)
            entry["backed_up"] = True
            entry["destination"] = str(dest)
            ui.success(f"Backed up: {source} -> {dest}")
            meta["items"].append(entry)

        (backup_dir / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        ui.success(f"Backup created: {backup_dir}")
        return backup_dir

    # ------------------------------------------------------------------ list
    def list_backups(self) -> list[Path]:
        """Return backup directories sorted newest first."""
        if not self.backup_root.exists():
            return []
        backs = sorted(
            [p for p in self.backup_root.iterdir() if p.is_dir() and (p / "meta.json").exists()],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        return backs

    def describe(self, backup_dir: Path) -> dict:
        meta_file = backup_dir / "meta.json"
        if meta_file.exists():
            return json.loads(meta_file.read_text(encoding="utf-8"))
        return {}

    # ------------------------------------------------------------------ restore
    def restore(self, backup_dir: Path, target_home: Optional[Path] = None, dry_run: bool = False) -> bool:
        """Restore a backup: copy mirrored items back to their HOME-relative locations.

        Never overwrites an existing file without the caller having approved it
        (caller must confirm before invoking). Returns True on success.
        """
        target_home = target_home or HOME
        meta_file = backup_dir / "meta.json"
        if not meta_file.exists():
            ui.error(f"No meta.json in {backup_dir}; cannot restore.")
            return False

        meta = json.loads(meta_file.read_text(encoding="utf-8"))
        restored = 0
        for item in meta.get("items", []):
            if not item.get("backed_up"):
                continue
            dest_in_backup = Path(item["destination"])
            source_str = item["source"]
            # Determine where to restore: original source path (under target_home).
            src_path = Path(source_str)
            try:
                rel = src_path.resolve().relative_to(HOME.resolve())
            except ValueError:
                rel = Path(src_path.name)
            restore_target = target_home / rel

            if dry_run:
                ui.info(f"[dry-run] would restore {dest_in_backup} -> {restore_target}")
                restored += 1
                continue

            if restore_target.exists():
                ui.warn(f"Restore target exists (will not auto-overwrite): {restore_target}")
                continue
            if dest_in_backup.is_dir():
                restore_target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(dest_in_backup, restore_target, dirs_exist_ok=True)
            else:
                restore_target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dest_in_backup, restore_target)
            ui.success(f"Restored: {restore_target}")
            restored += 1

        ui.success(f"Restore complete ({restored} item(s)) from {backup_dir}")
        return True


__all__ = ["BackupManager", "BACKUP_ROOT"]
