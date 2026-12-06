# Everbloom SSH — Integration Testing

## Automated: local Paramiko demo server (default)

`tests/test_integration_local_server.py` starts a **real SSH server** in-process using Paramiko's server mode on `127.0.0.1` (ephemeral port), with:

- password authentication (accepts one test password, rejects others)
- exec channels (`echo ...`, `exit 7`)
- an SFTP subsystem backed by a temp directory (filesystem interface)
- direct-tcpip relaying to a local TCP echo server (for local-forwarding tests)

It then drives the actual Everbloom SSH client core against it and asserts:

1. Unknown host key → refused with the SHA256 fingerprint; after explicit trust → connects.
2. `echo` output and exit status 7 propagate correctly; disconnect/reconnect works.
3. Wrong password → authentication failure (after trust).
4. Server restarted with a different host key on the same port → `ChangedHostKeyError`.
5. SFTP upload → list → download (content match) → mkdir → rename → delete file → delete dir.
6. Local port forwarding through the SSH tunnel round-trips bytes to the echo server; stopping the session works.

No external network, no system `sshd`, no root needed. Run everything with:

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest tests/ -q
```

## Manual: against a real OpenSSH server

Use an isolated config home so tests never touch your real profiles/keys:

```bash
export EVERBLOOM_SSH_HOME=/tmp/everbloom-test-home
mkdir -p "$EVERBLOOM_SSH_HOME"

# 1. Key + profile
everbloom-ssh keygen --type ed25519 --out "$EVERBLOOM_SSH_HOME/keys/id_test"
everbloom-ssh keys pub "$EVERBLOOM_SSH_HOME/keys/id_test"
ssh-copy-id -i "$EVERBLOOM_SSH_HOME/keys/id_test.pub" alice@your-server   # or install manually
everbloom-ssh add testbox --host your-server --user alice --auth key \
  --key "$EVERBLOOM_SSH_HOME/keys/id_test"

# 2. Host-key flow
everbloom-ssh verify testbox      # expect: unknown (first time)
everbloom-ssh trust testbox       # compare fingerprint with the server console, confirm
everbloom-ssh verify testbox      # expect: trusted

# 3. Exec / shell / SFTP / forwarding smoke tests
everbloom-ssh exec testbox "uname -a && whoami"
everbloom-ssh connect testbox --command "df -h"
echo hello > /tmp/hello.txt
everbloom-ssh sftp testbox upload /tmp/hello.txt /tmp/hello-everbloom.txt
everbloom-ssh sftp testbox ls /tmp
everbloom-ssh sftp testbox download /tmp/hello-everbloom.txt /tmp/hello-back.txt
everbloom-ssh forward local testbox --local-port 18080 --remote-host 127.0.0.1 --remote-port 22 &
curl -v telnet://127.0.0.1:18080/ </dev/null || true   # banner via tunnel (then Ctrl-C the forward)

# 4. History
everbloom-ssh logs --limit 10
```

### Negative tests to run manually

- `verify` after stopping the server → connection error (expected).
- Restart the server with a regenerated host key → connect must refuse with CHANGED; `trust` must refuse to overwrite.
- Wrong password profile → authentication failure recorded in `logs` (password itself must not appear).
- `sftp rm` on a non-empty directory without `--recursive` → refused.

### Setting up a throwaway sshd (Ubuntu)

```bash
sudo apt install -y openssh-server
sudo systemctl start ssh   # or: sudo service ssh start
# create a dedicated test user, install your test public key, then run the steps above
```

On Termux, OpenSSH server is available via `pkg install openssh` (`sshd`); generate host keys with `ssh-keygen -A` and run `sshd -p 8022` for a local-only test instance. Point a test profile at `127.0.0.1:8022`.

## CI notes

- Tests bind only `127.0.0.1` ephemeral ports and use `tmp_path` for all state.
- The demo-server password exists only inside the test module (`PASSWORD` constant) and is used solely against the in-process server.
- Set `EVERBLOOM_SSH_HOME` in any manual/CI runs that invoke the CLI, so a developer's real config is never mutated by tests (the pytest CLI tests already do this via fixtures).
