"""CLI-level tests through everbloom_ssh.cli.main (in-process)."""
import json
import socket
import stat

import pytest

from everbloom_ssh import cli


def free_closed_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def run(home_env, capsys, *argv):
    code = cli.main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out + captured.err


def test_add_list_show_edit_remove(home_env, capsys):
    code, out = run(home_env, capsys, "add", "alpha", "--host", "example.test",
                    "--user", "alice", "--auth", "agent", "--port", "2222")
    assert code == 0 and "alpha" in out

    code, out = run(home_env, capsys, "list")
    assert code == 0 and "alice@example.test:2222" in out

    code, out = run(home_env, capsys, "list", "--json")
    assert code == 0
    data = json.loads(out)
    assert data[0]["name"] == "alpha" and data[0]["auth_type"] == "agent"
    assert "password" not in data[0]

    code, out = run(home_env, capsys, "show", "alpha")
    assert code == 0 and "never stored" in out

    code, _ = run(home_env, capsys, "edit", "alpha", "--port", "22")
    assert code == 0

    code, _ = run(home_env, capsys, "remove", "alpha", "--yes")
    assert code == 0
    code, _ = run(home_env, capsys, "show", "alpha")
    assert code == 1


def test_add_duplicate_rejected(home_env, capsys):
    run(home_env, capsys, "add", "dup", "--host", "h.test", "--user", "alice", "--auth", "agent")
    code, out = run(home_env, capsys, "add", "dup", "--host", "h.test", "--user", "alice", "--auth", "agent")
    assert code == 1 and "already exists" in out


def test_config_commands(home_env, capsys):
    code, out = run(home_env, capsys, "config", "init")
    assert code == 0
    code, out = run(home_env, capsys, "config", "path")
    assert code == 0 and "cli-home" in out
    code, _ = run(home_env, capsys, "config", "set", "default_timeout", "25")
    assert code == 0
    code, out = run(home_env, capsys, "config", "show")
    assert code == 0 and "25" in out
    code, _ = run(home_env, capsys, "config", "set", "bogus_key", "1")
    assert code == 2


def test_keygen_and_keys_commands(home_env, capsys, tmp_path):
    key_path = home_env / "keys" / "cli_key"
    code, out = run(home_env, capsys, "keygen", "--type", "ed25519", "--out", str(key_path), "--comment", "cli@test")
    assert code == 0
    assert key_path.is_file()
    assert stat.S_IMODE(key_path.stat().st_mode) == 0o600
    assert "SHA256:" in out

    code, out = run(home_env, capsys, "keys", "pub", str(key_path))
    assert code == 0 and out.strip().startswith("ssh-ed25519 AAAA")

    code, out = run(home_env, capsys, "keys", "install-help", str(key_path), "--user", "alice", "--host", "example.test")
    assert code == 0 and "ssh-copy-id" in out and "alice@example.test" in out

    code, out = run(home_env, capsys, "keys", "list")
    assert code == 0 and "cli_key" in out


def test_failed_connection_logged(home_env, capsys, monkeypatch):
    port = free_closed_port()
    run(home_env, capsys, "add", "dead", "--host", "127.0.0.1", "--user", "alice",
        "--port", str(port), "--auth", "password", "--timeout", "3")
    monkeypatch.setattr(cli.getpass, "getpass", lambda prompt="": "irrelevant-pw")
    code, out = run(home_env, capsys, "connect", "dead", "--command", "echo hi")
    assert code == 1
    code, out = run(home_env, capsys, "logs", "--limit", "5")
    assert code == 0 and "dead" in out and "failure" in out
    assert "irrelevant-pw" not in out


def test_version_and_default_summary(home_env, capsys):
    code, out = run(home_env, capsys, "version")
    assert code == 0 and "White Lily" in out
    code, out = run(home_env, capsys)
    assert code == 0 and "Profiles: 0" in out


def test_gui_unavailable_on_termux_explains(home_env, capsys):
    code, out = run(home_env, capsys, "gui")
    # On this Termux host PySide6 is absent: clear RuntimeError path -> code 1
    # (on a Linux desktop with PySide6 this exits via the GUI instead).
    assert code in (0, 1)
    if code == 1:
        assert "PySide6" in out or "Everbloom" in out or "unavailable" in out.lower()
