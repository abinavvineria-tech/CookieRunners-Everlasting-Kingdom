"""SFTP operations over an established :class:`SSHConnection`.

All remote paths are POSIX paths handled by the server. Deletion is
deliberate: the manager refuses to delete a non-empty directory unless
``recursive=True`` is passed, and the CLI/TUI always confirm first.
"""

from __future__ import annotations

import posixpath
import stat as stat_module
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Callable

import paramiko

from everbloom_ssh.core.errors import SFTPError, ValidationError

if TYPE_CHECKING:
    from everbloom_ssh.connections.manager import SSHConnection

ProgressCallback = Callable[[int, int], None]
"""Called as (bytes_transferred, total_bytes)."""


def _progress_adapter(progress: ProgressCallback | None, total_hint: int = 0):
    """Adapt Paramiko's transfer callback to (transferred, total).

    Paramiko versions differ: some call ``callback(transferred, data,
    total)``, newer ones call ``callback(transferred, total)``.
    """
    if progress is None:
        return None

    def callback(*args) -> None:
        if len(args) >= 3:
            transferred, total = int(args[0]), int(args[2])
        elif len(args) == 2:
            transferred, total = int(args[0]), int(args[1])
        elif len(args) == 1:
            transferred, total = int(args[0]), total_hint
        else:
            return
        progress(transferred, total or total_hint)

    return callback


@dataclass(frozen=True)
class RemoteEntry:
    name: str
    path: str
    is_dir: bool
    size: int
    modified: datetime | None
    permissions: str
    longname: str = ""

    def size_display(self) -> str:
        if self.is_dir:
            return "—"
        size = self.size
        for unit in ("B", "KiB", "MiB", "GiB"):
            if size < 1024 or unit == "GiB":
                return f"{size} {unit}" if unit == "B" else f"{size:.1f} {unit}"
            size = size / 1024.0  # type: ignore[assignment]
        return f"{size} B"


def _entry_from_attr(sftp: paramiko.SFTPClient, dirname: str, attr: paramiko.SFTPAttributes) -> RemoteEntry:
    # Paramiko sets .filename only on listdir responses; stat responses
    # have no filename attribute at all — fall back to the dirname/path.
    name = getattr(attr, "filename", None) or posixpath.basename(dirname.rstrip("/")) or dirname
    path = posixpath.join(dirname, name) if dirname not in ("", ".") else name
    modified = None
    if attr.st_mtime:
        modified = datetime.fromtimestamp(attr.st_mtime, tz=timezone.utc).astimezone()
    mode = attr.st_mode or 0
    kind = "d" if stat_module.S_ISDIR(mode) else ("l" if stat_module.S_ISLNK(mode) else "-")
    perms = kind + "".join(
        ch if (mode & bit) else "-"
        for bit, ch in (
            (0o400, "r"), (0o200, "w"), (0o100, "x"),
            (0o040, "r"), (0o020, "w"), (0o010, "x"),
            (0o004, "r"), (0o002, "w"), (0o001, "x"),
        )
    )
    return RemoteEntry(
        name=name,
        path=path,
        is_dir=stat_module.S_ISDIR(mode),
        size=int(attr.st_size or 0),
        modified=modified,
        permissions=perms,
        longname=getattr(attr, "longname", "") or "",
    )


class SFTPManager:
    """File operations on the remote host via one SFTP session."""

    def __init__(self, connection: "SSHConnection") -> None:
        self._connection = connection
        self._sftp: paramiko.SFTPClient | None = None

    # -- session ------------------------------------------------------------
    @property
    def sftp(self) -> paramiko.SFTPClient:
        if self._sftp is None:
            self._sftp = self._connection.transport.open_sftp_client()
        return self._sftp

    def close(self) -> None:
        if self._sftp is not None:
            try:
                self._sftp.close()
            finally:
                self._sftp = None

    def __enter__(self) -> "SFTPManager":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # -- queries ---------------------------------------------------------------
    def list_dir(self, path: str = ".") -> list[RemoteEntry]:
        try:
            full = self.sftp.normalize(path) if path != "." else self.sftp.normalize(".")
            attrs = self.sftp.listdir_attr(full)
        except (OSError, IOError) as exc:
            raise SFTPError(f"Cannot list remote directory {path!r}: {exc}") from exc
        entries = [_entry_from_attr(self.sftp, full, a) for a in attrs]
        entries.sort(key=lambda e: (not e.is_dir, e.name.lower()))
        return entries

    def stat(self, path: str) -> RemoteEntry:
        try:
            attr = self.sftp.stat(path)
        except (OSError, IOError) as exc:
            raise SFTPError(f"Cannot stat remote path {path!r}: {exc}") from exc
        dirname, basename = posixpath.split(path)
        entry = _entry_from_attr(self.sftp, dirname or ".", attr)
        return RemoteEntry(
            name=basename or path,
            path=path,
            is_dir=entry.is_dir,
            size=entry.size,
            modified=entry.modified,
            permissions=entry.permissions,
            longname=entry.longname,
        )

    def exists(self, path: str) -> bool:
        try:
            self.sftp.stat(path)
            return True
        except (OSError, IOError):
            return False

    def is_dir_remote(self, path: str) -> bool:
        try:
            return stat_module.S_ISDIR(self.sftp.stat(path).st_mode or 0)
        except (OSError, IOError):
            return False

    # -- transfers -------------------------------------------------------------
    def upload(self, local_path: Path, remote_path: str, progress: ProgressCallback | None = None) -> str:
        local_path = Path(local_path).expanduser()
        if not local_path.is_file():
            raise ValidationError(f"Local file not found: {local_path}")
        remote = remote_path
        if remote.endswith("/") or self.is_dir_remote(remote):
            remote = posixpath.join(remote, local_path.name)
        total = local_path.stat().st_size
        try:
            self.sftp.put(str(local_path), remote, callback=_progress_adapter(progress, total), confirm=True)
        except (OSError, IOError) as exc:
            raise SFTPError(f"Upload to {remote!r} failed: {exc}") from exc
        return remote

    def download(self, remote_path: str, local_path: Path, progress: ProgressCallback | None = None) -> Path:
        local_path = Path(local_path).expanduser()
        if local_path.is_dir() or str(local_path).endswith("/"):
            local_path = local_path / posixpath.basename(remote_path)
        local_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            total = self.stat(remote_path).size
        except SFTPError:
            total = 0
        try:
            self.sftp.get(remote_path, str(local_path), callback=_progress_adapter(progress, total))
        except (OSError, IOError) as exc:
            raise SFTPError(f"Download from {remote_path!r} failed: {exc}") from exc
        return local_path

    # -- manipulation ------------------------------------------------------------
    def mkdir(self, path: str) -> None:
        try:
            self.sftp.mkdir(path)
        except (OSError, IOError) as exc:
            raise SFTPError(f"Cannot create remote directory {path!r}: {exc}") from exc

    def ensure_dir(self, path: str) -> None:
        """Create *path* and any missing parents on the remote host."""
        if self.is_dir_remote(path):
            return
        parent = posixpath.dirname(path.rstrip("/"))
        if parent and parent != path:
            self.ensure_dir(parent)
        self.mkdir(path)

    def rename(self, old_path: str, new_path: str) -> None:
        try:
            try:
                self.sftp.posix_rename(old_path, new_path)
            except (OSError, IOError, AttributeError):
                self.sftp.rename(old_path, new_path)
        except (OSError, IOError) as exc:
            raise SFTPError(f"Cannot rename {old_path!r} -> {new_path!r}: {exc}") from exc

    def delete(self, path: str, recursive: bool = False) -> None:
        if self.is_dir_remote(path):
            if not recursive:
                entries = self.list_dir(path)
                if entries:
                    raise SFTPError(
                        f"Remote directory {path!r} is not empty "
                        "(pass recursive=True / --recursive to delete its contents)"
                    )
            else:
                for entry in self.list_dir(path):
                    self.delete(entry.path, recursive=True)
            try:
                self.sftp.rmdir(path)
            except (OSError, IOError) as exc:
                raise SFTPError(f"Cannot remove remote directory {path!r}: {exc}") from exc
        else:
            try:
                self.sftp.remove(path)
            except (OSError, IOError) as exc:
                raise SFTPError(f"Cannot delete remote file {path!r}: {exc}") from exc
