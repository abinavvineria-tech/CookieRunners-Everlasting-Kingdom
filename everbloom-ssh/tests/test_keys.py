"""Unit tests: key generation, import, permissions, listing."""
import stat

import pytest

from everbloom_ssh.core.errors import KeyManagementError, ValidationError
from everbloom_ssh.security.keys import (
    fingerprint_for,
    generate_key_pair,
    import_key,
    list_keys,
    load_private_key,
    public_key_text_for,
)


def test_generate_ed25519(tmp_path):
    out = tmp_path / "id_test"
    info = generate_key_pair("ed25519", out, comment="alice@test")
    assert out.is_file() and info.public_path.is_file()
    assert stat.S_IMODE(out.stat().st_mode) == 0o600
    assert info.key_type == "ssh-ed25519"
    assert info.fingerprint.startswith("SHA256:")
    assert info.public_key_text.startswith("ssh-ed25519 AAAA")
    assert info.public_key_text.endswith("alice@test")
    # Loads back through Paramiko and derives the same public key.
    key = load_private_key(out)
    assert key.get_name() == "ssh-ed25519"
    assert public_key_text_for(out).startswith("ssh-ed25519 AAAA")


def test_generate_rsa_and_refuses_overwrite(tmp_path):
    out = tmp_path / "id_rsa_test"
    info = generate_key_pair("rsa", out, bits=2048)
    assert info.key_type == "ssh-rsa"
    with pytest.raises(KeyManagementError):
        generate_key_pair("rsa", out, bits=2048)
    # Explicit overwrite is allowed.
    generate_key_pair("rsa", out, bits=2048, overwrite=True)


def test_generate_rejects_weak_rsa_and_bad_type(tmp_path):
    with pytest.raises(ValidationError):
        generate_key_pair("rsa", tmp_path / "x", bits=1024)
    with pytest.raises(ValidationError):
        generate_key_pair("dsa", tmp_path / "y")


def test_passphrase_protected_key(tmp_path):
    out = tmp_path / "id_enc"
    generate_key_pair("ed25519", out, passphrase="correct horse battery staple")
    with pytest.raises(KeyManagementError):
        load_private_key(out)
    key = load_private_key(out, "correct horse battery staple")
    assert key.get_name() == "ssh-ed25519"
    assert fingerprint_for(out, "correct horse battery staple").startswith("SHA256:")


def test_import_key_copies_with_0600(tmp_path):
    src = tmp_path / "src_key"
    generate_key_pair("ed25519", src)
    dest_dir = tmp_path / "keys"
    info = import_key(src, dest_dir / "imported")
    assert stat.S_IMODE((dest_dir / "imported").stat().st_mode) == 0o600
    assert info.public_path.is_file()
    with pytest.raises(KeyManagementError):
        import_key(src, dest_dir / "imported")


def test_list_keys(tmp_path):
    generate_key_pair("ed25519", tmp_path / "id_a")
    generate_key_pair("ed25519", tmp_path / "id_enc", passphrase="pw12345")
    summaries = {s.path.name: s for s in list_keys(tmp_path)}
    assert summaries["id_a"].fingerprint.startswith("SHA256:")
    assert summaries["id_a"].has_public is True
    assert summaries["id_enc"].fingerprint is None  # encrypted without passphrase


def test_private_key_contents_never_in_public_text(tmp_path):
    out = tmp_path / "id_secret"
    info = generate_key_pair("ed25519", out)
    private_bytes = out.read_bytes()
    assert b"BEGIN" not in info.public_key_text.encode()
    assert private_bytes.decode() not in info.public_key_text
