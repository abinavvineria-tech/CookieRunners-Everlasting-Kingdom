"""Typed exceptions for Everbloom SSH.

Every deliberately-raised error in the application derives from
:class:`EverbloomSSHError` so the CLI/TUI/GUI can present it cleanly
and never leak credentials or tracebacks by default.
"""

from __future__ import annotations


class EverbloomSSHError(Exception):
    """Base class for all Everbloom SSH errors."""


class ValidationError(EverbloomSSHError):
    """User-supplied input failed validation."""

class ProfileNotFoundError(EverbloomSSHError):
    """A named server profile does not exist."""

class ProfileExistsError(EverbloomSSHError):
    """A profile with this name already exists."""

class UnknownHostKeyError(EverbloomSSHError):
    """The server host key is not in known_hosts.

    Carries the SHA256 fingerprint so the user can verify it out of
    band and explicitly trust it with ``everbloom-ssh trust``.
    """

    def __init__(self, hostname: str, fingerprint: str, key_type: str) -> None:
        self.hostname = hostname
        self.fingerprint = fingerprint
        self.key_type = key_type
        super().__init__(
            f"Unknown host key for {hostname} ({key_type} {fingerprint}). "
            "Refusing to connect. Verify the fingerprint out of band, then run "
            f"'everbloom-ssh trust' for this host."
        )


class ChangedHostKeyError(EverbloomSSHError):
    """The server presented a different host key than the trusted one."""

    def __init__(self, hostname: str, fingerprint: str, key_type: str) -> None:
        self.hostname = hostname
        self.fingerprint = fingerprint
        self.key_type = key_type
        super().__init__(
            f"Host key for {hostname} has CHANGED ({key_type} {fingerprint}). "
            "This could indicate a man-in-the-middle attack or a reinstalled "
            "server. Connection refused. Investigate before trusting anything new."
        )


class AuthenticationFailedError(EverbloomSSHError):
    """SSH authentication was rejected by the server."""

class ConnectionFailedError(EverbloomSSHError):
    """The TCP/SSH connection could not be established."""

class SFTPError_(EverbloomSSHError):
    """An SFTP operation failed."""

# Friendly alias without trailing underscore in user-facing imports.
SFTPError = SFTPError_

class KeyManagementError(EverbloomSSHError):
    """Key generation, import or loading failed."""

class ForwardingError(EverbloomSSHError):
    """Port forwarding setup or teardown failed."""

class ConfigurationError(EverbloomSSHError):
    """Configuration files are missing, corrupt or unreadable."""
