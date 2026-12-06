"""Unit tests: secret redaction and connection history."""
import stat

from everbloom_ssh.logging.history import HistoryStore, entry_for_profile
from everbloom_ssh.logging.redact import redact
from everbloom_ssh.profiles.models import ServerProfile


def test_redact_known_secrets():
    out = redact("connecting with hunter2 done", secrets=("hunter2",))
    assert out == "connecting with *** done"


def test_redact_patterns():
    assert "s3cret" not in redact("password=s3cret host=x")
    assert "s3cret" not in redact("Password: s3cret")
    assert "KEYDATA" not in redact(
        "-----BEGIN OPENSSH PRIVATE KEY-----\nKEYDATA\n-----END OPENSSH PRIVATE KEY-----"
    )


def test_history_append_read_filter_clear(tmp_path):
    store = HistoryStore(tmp_path / "history.jsonl")
    profile = ServerProfile(name="alpha", host="example.test", username="alice", auth_type="agent")
    store.append(entry_for_profile(profile, "success", "SSH-2.0-OpenSSH", duration_s=0.42, secrets=("do-not-store",)))
    store.append(entry_for_profile(profile, "failure", "password=leaked", duration_s=None))
    assert stat.S_IMODE(store.path.stat().st_mode) == 0o600

    entries = store.read(limit=10)
    assert [e.status for e in entries] == ["failure", "success"]  # latest first
    assert "leaked" not in entries[0].message

    only = store.read(limit=10, profile="alpha")
    assert len(only) == 2
    assert store.read(limit=10, profile="other") == []

    removed = store.clear()
    assert removed == 2
    assert store.read() == []
