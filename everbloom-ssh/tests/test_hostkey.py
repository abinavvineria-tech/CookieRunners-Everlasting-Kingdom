"""Unit tests: strict host-key policy, fingerprints, known_hosts append."""
import base64
import hashlib
import io

import paramiko
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from everbloom_ssh.core.errors import ChangedHostKeyError, UnknownHostKeyError
from everbloom_ssh.security.hostkey import (
    StrictHostKeyPolicy,
    append_trusted_host,
    fingerprint_sha256,
    known_hosts_line,
)


def make_ed25519():
    pem = Ed25519PrivateKey.generate().private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.OpenSSH,
        serialization.NoEncryption(),
    )
    return paramiko.Ed25519Key.from_private_key(io.StringIO(pem.decode()))


def test_fingerprint_format():
    key = make_ed25519()
    fp = fingerprint_sha256(key)
    expected = "SHA256:" + base64.b64encode(hashlib.sha256(key.asbytes()).digest()).decode().rstrip("=")
    assert fp == expected
    assert fp.startswith("SHA256:")


def test_unknown_key_is_refused(tmp_path):
    known_hosts = tmp_path / "known_hosts"
    known_hosts.write_text("")
    policy = StrictHostKeyPolicy(known_hosts)
    with pytest.raises(UnknownHostKeyError) as excinfo:
        policy.missing_host_key(None, "example.test", make_ed25519())
    assert excinfo.value.fingerprint.startswith("SHA256:")


def test_trusted_key_accepted_and_changed_refused(tmp_path):
    known_hosts = tmp_path / "known_hosts"
    key = make_ed25519()
    assert append_trusted_host(known_hosts, "example.test", 22, key) is True
    # Idempotent for the same key.
    assert append_trusted_host(known_hosts, "example.test", 22, key) is False

    policy = StrictHostKeyPolicy(known_hosts)
    policy.missing_host_key(None, "example.test", key)  # must not raise

    other = make_ed25519()
    assert policy.status_for("example.test", other) == "changed"
    with pytest.raises(ChangedHostKeyError):
        policy.missing_host_key(None, "example.test", other)
    with pytest.raises(ChangedHostKeyError):
        append_trusted_host(known_hosts, "example.test", 22, other)


def test_nonstandard_port_line_format():
    key = make_ed25519()
    line = known_hosts_line("example.test", 2222, key)
    assert line.startswith("[example.test]:2222 ssh-ed25519 ")
    line22 = known_hosts_line("example.test", 22, key)
    assert line22.startswith("example.test ssh-ed25519 ")


def test_bracket_port_entry_trusted_for_host(tmp_path):
    known_hosts = tmp_path / "known_hosts"
    key = make_ed25519()
    append_trusted_host(known_hosts, "example.test", 2222, key)
    policy = StrictHostKeyPolicy(known_hosts)
    assert policy.status_for("example.test", key) == "trusted"
    policy.missing_host_key(None, "example.test", key)  # must not raise
