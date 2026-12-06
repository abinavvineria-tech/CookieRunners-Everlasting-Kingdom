"""SSH key management: generate, import, inspect — never leak private keys.

* Ed25519 and RSA keys are generated with the ``cryptography``
  library and serialised in OpenSSH format (readable by Paramiko,
  OpenSSH ``ssh``/``ssh-keygen``, and every common SSH server).
* Private keys are always written with mode ``0600``; existing files
  are never overwritten unless the caller explicitly allows it.
* Private key *contents* are never returned for display and never
  logged. Only the public key and its SHA256 fingerprint are shown.
"""

from __future__ import annotations

import base64
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

import paramiko
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, rsa

from everbloom_ssh.core.errors import KeyManagementError, ValidationError
from everbloom_ssh.security.hostkey import fingerprint_sha256

KEY_TYPES = ("ed25519", "rsa")
_MIN_RSA_BITS = 2048


@dataclass(frozen=True)
class KeyPairInfo:
    private_path: Path
    public_path: Path
    key_type: str
    public_key_text: str
    fingerprint: str


@dataclass(frozen=True)
class KeySummary:
    path: Path
    key_type: str
    fingerprint: str | None  # None when encrypted/unreadable without passphrase
    has_public: bool
    note: str = ""


def _open_private_bytes(priv, passphrase: str | None) -> bytes:
    encryption = (
        serialization.BestAvailableEncryption(passphrase.encode("utf-8"))
        if passphrase
        else serialization.NoEncryption()
    )
    return priv.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.OpenSSH,
        encryption,
    )


def _public_text_from_private_bytes(pem: bytes, comment: str) -> str:
    """Derive the ``ssh-... AAA... comment`` line via Paramiko."""
    key = load_private_key_from_bytes(pem)
    text = f"{key.get_name()} {base64.b64encode(key.asbytes()).decode('ascii')}"
    if comment:
        text += f" {comment}"
    return text


def generate_key_pair(
    key_type: str,
    output_path: Path,
    bits: int = 3072,
    comment: str = "",
    passphrase: str | None = None,
    overwrite: bool = False,
) -> KeyPairInfo:
    """Generate a new key pair at *output_path* (+ ``.pub`` sibling)."""
    key_type = (key_type or "").lower()
    if key_type not in KEY_TYPES:
        raise ValidationError(f"key_type must be one of {KEY_TYPES}, got {key_type!r}")
    if key_type == "rsa" and bits < _MIN_RSA_BITS:
        raise ValidationError(f"RSA bits must be >= {_MIN_RSA_BITS}, got {bits}")

    private_path = Path(output_path).expanduser()
    public_path = private_path.with_suffix(private_path.suffix + ".pub") \
        if private_path.suffix else Path(str(private_path) + ".pub")
    if not overwrite and (private_path.exists() or public_path.exists()):
        raise KeyManagementError(
            f"Refusing to overwrite existing key files: {private_path} / {public_path}"
        )

    if key_type == "ed25519":
        priv = ed25519.Ed25519PrivateKey.generate()
    else:
        priv = rsa.generate_private_key(public_exponent=65537, key_size=bits)

    pem = _open_private_bytes(priv, passphrase)
    # Derive the public key directly from the cryptography key object so
    # passphrase-encrypted keys work (no need to re-load the PEM).
    public_openssh = priv.public_key().public_bytes(
        serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH
    ).decode("ascii").strip()
    public_text = public_openssh + (f" {comment}" if comment else "")

    private_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Write private key with 0600 from the moment the file is created.
    fd = os.open(private_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(pem)
    except BaseException:
        raise
    os.chmod(private_path, 0o600)
    public_path.write_text(public_text + "\n", encoding="utf-8")
    try:
        os.chmod(public_path, 0o644)
    except OSError:
        pass

    loaded = load_private_key_from_bytes(pem, passphrase)
    return KeyPairInfo(
        private_path=private_path,
        public_path=public_path,
        key_type=loaded.get_name(),
        public_key_text=public_text,
        fingerprint=fingerprint_sha256(loaded),
    )


def load_private_key_from_bytes(data: bytes, passphrase: str | None = None) -> paramiko.PKey:
    import io

    last_error: Exception | None = None
    for cls in (paramiko.Ed25519Key, paramiko.RSAKey, paramiko.ECDSAKey):
        try:
            return cls.from_private_key(io.StringIO(data.decode("utf-8")), password=passphrase)
        except Exception as exc:  # wrong class for this file — try the next
            last_error = exc
    raise KeyManagementError(
        f"Could not load private key (unsupported format or wrong passphrase): {last_error}"
    )


def load_private_key(path: Path, passphrase: str | None = None) -> paramiko.PKey:
    """Load a private key file (Ed25519/RSA/ECDSA) via Paramiko."""
    path = Path(path).expanduser()
    if not path.is_file():
        raise KeyManagementError(f"Private key file not found: {path}")
    try:
        return load_private_key_from_bytes(path.read_bytes(), passphrase)
    except KeyManagementError:
        raise
    except OSError as exc:
        raise KeyManagementError(f"Cannot read private key {path}: {exc}") from exc


def public_key_text_for(private_path: Path, passphrase: str | None = None) -> str:
    """Return the OpenSSH public-key line for a private key file."""
    private_path = Path(private_path).expanduser()
    pub_path = Path(str(private_path) + ".pub")
    if pub_path.is_file():
        text = pub_path.read_text(encoding="utf-8").strip()
        if text.startswith(("ssh-rsa", "ssh-ed25519", "ecdsa-", "sk-")):
            return text
    key = load_private_key(private_path, passphrase)
    return f"{key.get_name()} {base64.b64encode(key.asbytes()).decode('ascii')}"


def fingerprint_for(private_path: Path, passphrase: str | None = None) -> str:
    return fingerprint_sha256(load_private_key(private_path, passphrase))


def import_key(
    source: Path,
    destination: Path,
    passphrase: str | None = None,
    overwrite: bool = False,
) -> KeyPairInfo:
    """Validate and copy an existing private key to *destination* (0600)."""
    source = Path(source).expanduser()
    destination = Path(destination).expanduser()
    if destination.suffix == ".pub" or str(destination).endswith(".pub"):
        raise ValidationError("Destination must be the private key path, not the .pub file")
    if not source.is_file():
        raise KeyManagementError(f"Source key not found: {source}")
    # Validate *before* copying anything.
    key = load_private_key(source, passphrase)
    if destination.exists() and not overwrite:
        raise KeyManagementError(f"Refusing to overwrite existing key: {destination}")

    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    shutil.copyfile(source, destination)
    os.chmod(destination, 0o600)

    public_text = public_key_text_for(destination, passphrase)
    public_path = Path(str(destination) + ".pub")
    src_pub = Path(str(source) + ".pub")
    if src_pub.is_file():
        shutil.copyfile(src_pub, public_path)
    else:
        public_path.write_text(public_text + "\n", encoding="utf-8")
    try:
        os.chmod(public_path, 0o644)
    except OSError:
        pass
    return KeyPairInfo(
        private_path=destination,
        public_path=public_path,
        key_type=key.get_name(),
        public_key_text=public_text,
        fingerprint=fingerprint_sha256(key),
    )


def list_keys(directory: Path) -> list[KeySummary]:
    """List private keys found in *directory* (public key files skipped)."""
    directory = Path(directory).expanduser()
    if not directory.is_dir():
        return []
    summaries: list[KeySummary] = []
    _non_key_names = {"known_hosts", "known_hosts.old", "authorized_keys", "config", "environment"}
    for entry in sorted(directory.iterdir()):
        if not entry.is_file() or entry.suffix == ".pub" or entry.name in _non_key_names:
            continue
        # Only files that actually look like private keys belong in this list.
        try:
            head = entry.read_bytes()[:512]
        except OSError:
            continue
        if b"PRIVATE KEY" not in head:
            continue
        has_public = Path(str(entry) + ".pub").exists()
        try:
            key = load_private_key(entry)
            summaries.append(KeySummary(entry, key.get_name(), fingerprint_sha256(key), has_public))
        except KeyManagementError as exc:
            note = "encrypted or unrecognised (passphrase required)" \
                if "passphrase" in str(exc).lower() or "format" in str(exc).lower() else str(exc)
            summaries.append(KeySummary(entry, "?", None, has_public, note))
    return summaries


def install_instructions(public_key: str, username: str = "", hostname: str = "") -> str:
    """How to install a public key on a server (shown in CLI/TUI/GUI)."""
    target = f"{username}@{hostname}" if username and hostname else "<user>@<server>"
    return (
        "To install this public key on a server, use ONE of:\n\n"
        "1) OpenSSH ssh-copy-id (installs into ~/.ssh/authorized_keys):\n"
        f"     ssh-copy-id -i <key>.pub {target}\n\n"
        "2) Manual install over SSH or your hosting panel:\n"
        "     mkdir -p ~/.ssh && chmod 700 ~/.ssh\n"
        "     echo '<public-key>' >> ~/.ssh/authorized_keys\n"
        "     chmod 600 ~/.ssh/authorized_keys\n\n"
        "3) Paste into your provider's SSH-key console (the .pub contents).\n\n"
        f"Public key:\n{public_key}\n\n"
        "Never copy the private key to the server. Disable password login "
        "on the server only after key login works."
    )
