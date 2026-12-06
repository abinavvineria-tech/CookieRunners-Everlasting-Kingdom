"""Strict SSH host-key verification.

Non-negotiable policy for Everbloom SSH:

* A host key is accepted ONLY if it exactly matches an entry in our
  own ``known_hosts`` file.
* Unknown host keys are refused (``UnknownHostKeyError``).
* Changed host keys are refused (``ChangedHostKeyError``).
* There is no auto-accept, no ``AutoAddPolicy``, anywhere — the only
  way to trust a key is the explicit ``everbloom-ssh trust`` flow,
  which shows the SHA256 fingerprint and requires confirmation.
"""

from __future__ import annotations

import base64
import hashlib
import socket
from dataclasses import dataclass
from pathlib import Path

import paramiko

from everbloom_ssh.core.config import ensure_private_file
from everbloom_ssh.core.errors import (
    ChangedHostKeyError,
    ConnectionFailedError,
    UnknownHostKeyError,
)


def fingerprint_sha256(key: paramiko.PKey) -> str:
    """OpenSSH-style SHA256 fingerprint, e.g. ``SHA256:AbC...``."""
    digest = hashlib.sha256(key.asbytes()).digest()
    return "SHA256:" + base64.b64encode(digest).decode("ascii").rstrip("=")


def _entries_for(hostkeys: paramiko.HostKeys, hostname: str) -> dict[str, paramiko.PKey]:
    """All trusted keys for *hostname*, including ``[host]:port`` forms."""
    entries: dict[str, paramiko.PKey] = {}
    direct = hostkeys.lookup(hostname)
    if direct:
        entries.update(dict(direct))
    bracket_prefix = f"[{hostname}]:"
    for stored_name in list(hostkeys.keys()):
        if stored_name.startswith(bracket_prefix):
            found = hostkeys.lookup(stored_name)
            if found:
                entries.update(dict(found))
    return entries


class StrictHostKeyPolicy(paramiko.MissingHostKeyPolicy):
    """Paramiko policy that only ever accepts pre-trusted host keys."""

    def __init__(self, known_hosts_path: Path) -> None:
        self.known_hosts_path = Path(known_hosts_path)
        self._hostkeys = self._load()

    def _load(self) -> paramiko.HostKeys:
        hk = paramiko.HostKeys()
        if self.known_hosts_path.exists():
            hk.load(str(self.known_hosts_path))
        return hk

    def reload(self) -> None:
        self._hostkeys = self._load()

    def status_for(self, hostname: str, key: paramiko.PKey) -> str:
        """Return 'trusted', 'unknown' or 'changed' for a presented key."""
        entries = _entries_for(self._hostkeys, hostname)
        if not entries:
            return "unknown"
        trusted = entries.get(key.get_name())
        if trusted is not None and trusted.asbytes() == key.asbytes():
            return "trusted"
        return "changed"

    def missing_host_key(  # noqa: D102 - documented on the class
        self,
        client: paramiko.SSHClient,
        hostname: str,
        key: paramiko.PKey,
    ) -> None:
        status = self.status_for(hostname, key)
        if status == "trusted":
            return
        fp = fingerprint_sha256(key)
        if status == "unknown":
            raise UnknownHostKeyError(hostname, fp, key.get_name())
        raise ChangedHostKeyError(hostname, fp, key.get_name())


@dataclass(frozen=True)
class CapturedHostKey:
    """A host key captured from a server without authenticating."""

    hostname: str
    port: int
    key_type: str
    fingerprint: str
    key: paramiko.PKey


def capture_host_key(hostname: str, port: int, timeout: int = 15) -> CapturedHostKey:
    """Connect at the transport level (no auth) and read the host key.

    Used by ``trust``/``verify`` so the user sees the fingerprint
    *before* any credentials are sent to the server.
    """
    try:
        sock = socket.create_connection((hostname, port), timeout=timeout)
    except OSError as exc:
        raise ConnectionFailedError(f"Cannot reach {hostname}:{port}: {exc}") from exc
    transport = paramiko.Transport(sock)
    try:
        transport.start_client(timeout=timeout)
        key = transport.get_remote_server_key()
    except Exception as exc:  # paramiko raises SSHException subclasses
        raise ConnectionFailedError(
            f"SSH handshake with {hostname}:{port} failed: {exc}"
        ) from exc
    finally:
        try:
            transport.close()
        except Exception:
            pass
    return CapturedHostKey(
        hostname=hostname,
        port=port,
        key_type=key.get_name(),
        fingerprint=fingerprint_sha256(key),
        key=key,
    )


def known_hosts_line(hostname: str, port: int, key: paramiko.PKey) -> str:
    """Format one known_hosts line (OpenSSH ``[host]:port`` form if needed)."""
    host_part = hostname if port == 22 else f"[{hostname}]:{port}"
    b64 = base64.b64encode(key.asbytes()).decode("ascii")
    return f"{host_part} {key.get_name()} {b64}"


def append_trusted_host(
    known_hosts_path: Path, hostname: str, port: int, key: paramiko.PKey
) -> bool:
    """Append *key* to known_hosts. Returns True if a line was added.

    Idempotent for the same key; raises ``ChangedHostKeyError`` if a
    different key is already trusted for this host/key-type.
    """
    path = Path(known_hosts_path)
    ensure_private_file(path)
    policy = StrictHostKeyPolicy(path)
    status = policy.status_for(hostname, key)
    if status == "trusted":
        return False
    if status == "changed":
        raise ChangedHostKeyError(hostname, fingerprint_sha256(key), key.get_name())
    line = known_hosts_line(hostname, port, key)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    return True


def trust_status(known_hosts_path: Path, hostname: str, key: paramiko.PKey) -> str:
    """'trusted' | 'unknown' | 'changed' for *key* against a known_hosts file."""
    return StrictHostKeyPolicy(Path(known_hosts_path)).status_for(hostname, key)
