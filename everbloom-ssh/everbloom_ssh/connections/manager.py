"""SSH connection engine built on Paramiko.

UI-independent: the CLI, Textual TUI and PySide6 GUI all drive this
same class. Credentials are obtained through a caller-supplied
``credential_provider(kind)`` callback (``getpass`` in the CLI,
password fields in the UIs) and are never stored on the profile,
never logged, and discarded after authentication.
"""

from __future__ import annotations

import select
import socket
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import paramiko

from everbloom_ssh.core.config import AppConfig
from everbloom_ssh.core.errors import (
    AuthenticationFailedError,
    ChangedHostKeyError,
    ConnectionFailedError,
    KeyManagementError,
    UnknownHostKeyError,
    ValidationError,
)
from everbloom_ssh.profiles.models import ServerProfile
from everbloom_ssh.security.hostkey import StrictHostKeyPolicy, fingerprint_sha256
from everbloom_ssh.security.keys import load_private_key

CredentialProvider = Callable[[str], str | None]
"""kind is 'password' or 'key_passphrase'; returns the secret or None."""


@dataclass(frozen=True)
class CommandResult:
    stdout: str
    stderr: str
    exit_status: int | None

    @property
    def success(self) -> bool:
        return self.exit_status == 0


class SSHConnection:
    """One live (or connectable) SSH session for a :class:`ServerProfile`."""

    def __init__(
        self,
        profile: ServerProfile,
        config: AppConfig | None = None,
        credential_provider: CredentialProvider | None = None,
    ) -> None:
        self.profile = profile
        self.config = config or AppConfig()
        self._provider = credential_provider
        self._client: paramiko.SSHClient | None = None
        self._connected_at: float | None = None
        self.remote_version: str | None = None

    # -- state ------------------------------------------------------------
    @property
    def is_connected(self) -> bool:
        client = self._client
        if client is None:
            return False
        transport = client.get_transport()
        return bool(transport and transport.is_active())

    @property
    def transport(self) -> paramiko.Transport:
        if not self.is_connected or self._client is None:
            raise ConnectionFailedError(f"Not connected to {self.profile.name!r}")
        transport = self._client.get_transport()
        assert transport is not None
        return transport

    def _ask(self, kind: str) -> str | None:
        if self._provider is None:
            return None
        return self._provider(kind)

    # -- authentication material ------------------------------------------
    def _build_auth_kwargs(self) -> dict:
        profile = self.profile
        kwargs: dict = {
            "hostname": profile.host,
            "port": profile.port,
            "username": profile.username,
            "timeout": profile.connect_timeout,
            "banner_timeout": profile.connect_timeout,
            "auth_timeout": profile.connect_timeout,
        }
        if profile.auth_type == "password":
            password = self._ask("password")
            if password is None:
                raise AuthenticationFailedError(
                    "No password was provided (authentication cancelled)"
                )
            kwargs.update(password=password, allow_agent=False, look_for_keys=False)
        elif profile.auth_type == "key":
            key_path = profile.expanded_key_path
            if key_path is None or not key_path.is_file():
                raise KeyManagementError(
                    f"Private key file not found for profile {profile.name!r}: {key_path}"
                )
            pkey = None
            last_error: Exception | None = None
            # First try without a passphrase; only prompt if the key is encrypted.
            try:
                pkey = load_private_key(key_path)
            except KeyManagementError as exc:
                last_error = exc
                passphrase = self._ask("key_passphrase")
                if passphrase:
                    pkey = load_private_key(key_path, passphrase)
            if pkey is None:
                raise KeyManagementError(
                    f"Could not load private key {key_path}: {last_error}"
                )
            kwargs.update(pkey=pkey, allow_agent=True, look_for_keys=False)
        elif profile.auth_type == "agent":
            kwargs.update(allow_agent=True, look_for_keys=True)
        return kwargs

    # -- lifecycle ----------------------------------------------------------
    def connect(self) -> None:
        """Connect (strict host-key check always applies)."""
        if self.is_connected:
            return
        self.config.ensure_dirs()
        client = paramiko.SSHClient()
        # Strict policy only: known_hosts entries are the sole trust source.
        policy = StrictHostKeyPolicy(self.config.known_hosts_file)
        client.set_missing_host_key_policy(policy)
        if self.config.known_hosts_file.exists():
            client.load_host_keys(str(self.config.known_hosts_file))
        try:
            client.connect(**self._build_auth_kwargs())
        except (UnknownHostKeyError, ChangedHostKeyError):
            client.close()
            raise
        except paramiko.BadHostKeyException as exc:
            # Paramiko compares loaded known_hosts entries itself and
            # raises this before consulting our policy — translate it
            # into Everbloom SSH's changed-host-key error (still refused).
            client.close()
            got = getattr(exc, "got_key", None)
            raise ChangedHostKeyError(
                self.profile.host,
                fingerprint_sha256(got) if got is not None else "(unavailable)",
                got.get_name() if got is not None else "?",
            ) from exc
        except paramiko.AuthenticationException as exc:
            client.close()
            raise AuthenticationFailedError(
                f"Authentication failed for {self.profile.target()}: server rejected the credentials"
            ) from exc
        except (paramiko.SSHException, socket.error, OSError, EOFError) as exc:
            client.close()
            raise ConnectionFailedError(
                f"Could not connect to {self.profile.target()}: {exc}"
            ) from exc
        transport = client.get_transport()
        if transport is not None:
            transport.set_keepalive(self.profile.keepalive)
            self.remote_version = transport.remote_version
        self._client = client
        self._connected_at = time.monotonic()

    def disconnect(self) -> None:
        if self._client is not None:
            try:
                self._client.close()
            finally:
                self._client = None
                self._connected_at = None
                self.remote_version = None

    def reconnect(self) -> None:
        """Disconnect and connect again (credentials are re-asked)."""
        self.disconnect()
        self.connect()

    def __enter__(self) -> "SSHConnection":
        self.connect()
        return self

    def __exit__(self, *exc) -> None:
        self.disconnect()

    # -- remote execution ---------------------------------------------------
    def run_command(self, command: str, timeout: float | None = None) -> CommandResult:
        """Run one command non-interactively and capture its output."""
        if not command or not command.strip():
            raise ValidationError("Command must not be empty")
        if not self.is_connected or self._client is None:
            raise ConnectionFailedError(f"Not connected to {self.profile.name!r}")
        stdin, stdout, stderr = self._client.exec_command(
            command, timeout=timeout if timeout is not None else self.profile.connect_timeout + 30
        )
        del stdin  # we never send stdin for one-shot commands
        out = stdout.read().decode("utf-8", errors="replace")
        err = stderr.read().decode("utf-8", errors="replace")
        status = stdout.channel.recv_exit_status()
        return CommandResult(stdout=out, stderr=err, exit_status=status)

    def interactive_shell(self, term: str = "xterm-256color") -> int:
        """Run a full interactive shell on the local TTY (POSIX only).

        Returns the remote shell's exit status (0 when unknown/closed).
        Restores terminal settings even on Ctrl-C / errors.
        """
        transport = self.transport
        channel = transport.open_session()
        channel.get_pty(term=term)
        channel.invoke_shell()

        is_tty = sys.stdin.isatty()
        old_settings = None
        if is_tty:
            try:
                import termios
                import tty

                fd = sys.stdin.fileno()
                old_settings = termios.tcgetattr(fd)
                tty.setraw(fd)
            except Exception:
                old_settings = None

        exit_status = 0
        try:
            while True:
                readers = [sys.stdin]
                rlist, _, _ = select.select(readers, [], [], 0.1)
                if sys.stdin in rlist:
                    try:
                        data = sys.stdin.buffer.read1(1024) if hasattr(sys.stdin.buffer, "read1") else sys.stdin.buffer.read(1024)
                    except (ValueError, OSError):
                        break
                    if not data:
                        break
                    channel.sendall(data)
                if channel.recv_ready():
                    data = channel.recv(4096)
                    if not data:
                        break
                    sys.stdout.buffer.write(data)
                    sys.stdout.buffer.flush()
                if channel.closed or channel.exit_status_ready():
                    # Drain any final output before leaving.
                    while channel.recv_ready():
                        data = channel.recv(4096)
                        if not data:
                            break
                        sys.stdout.buffer.write(data)
                        sys.stdout.buffer.flush()
                    if channel.exit_status_ready():
                        exit_status = channel.recv_exit_status()
                    break
        except KeyboardInterrupt:
            channel.send(b"\x03")
        finally:
            if old_settings is not None:
                try:
                    import termios

                    termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, old_settings)
                except Exception:
                    pass
            try:
                channel.close()
            except Exception:
                pass
        sys.stdout.write("\r\n")
        return exit_status

    # -- SFTP -----------------------------------------------------------------
    def open_sftp(self):
        """Open an SFTP session (caller closes it, or use SFTPManager)."""
        from everbloom_ssh.sftp.manager import SFTPManager

        return SFTPManager(self)

    def local_path(self) -> Path:
        return Path(self.profile.key_path).expanduser() if self.profile.key_path else Path(".")
