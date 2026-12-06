# 🌸 Everbloom SSH — White Lily Edition

**One Connection. One Kingdom. One United.**
*Everbloom SSH — Where Every Connection Blooms.*

A complete, security-first SSH client in Python 3.10+ for **Android Termux** and **Ubuntu/Linux**, with a shared core driving three interfaces:

- **CLI** — scriptable commands for connections, SFTP, keys, forwarding, logs
- **TUI** — White Lily Textual dashboard (fully supported on Termux)
- **GUI** — PySide6 desktop app (Linux desktop only; see Platform notes)

SSH/SFTP are implemented with [Paramiko](https://www.paramiko.org/) behind a UI-independent core. The design system is White Lily: Pearl White `#F8F7F0`, Lily White `#FFFFFF`, Royal Gold `#D8BD78`, Soft Green `#A8C5A0`, Botanical Green `#536D55`, Midnight `#182332`.

---

## Security model (the short version)

- **Strict host-key verification, always.** Unknown host keys are refused; changed host keys are refused. There is no auto-accept anywhere.
- The only way to trust a host is `everbloom-ssh trust <profile>`, which shows the **SHA256 fingerprint** and requires your explicit confirmation (or an exact `--fingerprint` match for scripts).
- **Passwords and passphrases are never stored** in profiles, never written to disk, and never logged. Profiles record only *how* to authenticate.
- Config directory `0700`; profiles / known_hosts / history / settings `0600`; generated private keys `0600`; atomic writes.
- Logs and history pass through secret redaction.

See [docs/SECURITY.md](docs/SECURITY.md) for the full model and limitations.

## Quick start

### Termux (Android)

```bash
bash install_termux.sh          # installs python-pynacl + python-cryptography via pkg, creates .venv, installs a launcher
everbloom-ssh version
everbloom-ssh keygen --type ed25519
everbloom-ssh keys pub ~/.config/everbloom-ssh/keys/id_everbloom_ed25519
# Install that public key on your server (ssh-copy-id or your provider's console)
everbloom-ssh add myserver --host example.com --user alice \
  --auth key --key ~/.config/everbloom-ssh/keys/id_everbloom_ed25519
everbloom-ssh trust myserver    # verify fingerprint out of band, then confirm
everbloom-ssh                   # White Lily TUI
everbloom-ssh connect myserver  # interactive shell
./run.sh                        # menu launcher: TUI, profiles, keys, SFTP, forwarding, logs, tests
~/run-everbloom-ssh.sh list     # same launcher from your home directory (informal shortcut wrapper)
```

> Termux note: the installer deliberately uses `pkg install python-pynacl python-cryptography` and a `--system-site-packages` venv. Pip-building PyNaCl's bundled libsodium fails on Android, and pip-built cryptography wheels can be broken on Termux's Python. See [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

### Ubuntu/Linux

```bash
bash install_linux.sh           # CLI + TUI
bash install_linux.sh --gui     # also PySide6 GUI + desktop launcher
everbloom-ssh keygen --type ed25519
everbloom-ssh add myserver --host example.com --user alice --auth key \
  --key ~/.config/everbloom-ssh/keys/id_everbloom_ed25519
everbloom-ssh trust myserver
everbloom-ssh gui               # desktop GUI
```

## Platform notes (honest limitations)

| Interface | Termux/Android | Ubuntu/Linux |
|---|---|---|
| CLI | ✅ fully supported | ✅ fully supported |
| TUI (Textual) | ✅ fully supported | ✅ fully supported |
| GUI (PySide6) | ❌ not supported natively — `everbloom-ssh gui` prints an explanation and exits 1 | ✅ install with `--gui` |
| Interactive shell | ✅ (POSIX TTY) | ✅ |
| SSH agent auth | Works with `ssh-agent` (`SSH_AUTH_SOCK`) if you run one | ✅ |

## CLI reference

```
everbloom-ssh                            TUI on a TTY, dashboard summary otherwise
everbloom-ssh add NAME --host H --user U [--port 22] [--auth key|password|agent]
                                         [--key PATH] [--timeout N] [--keepalive N]
everbloom-ssh list [--json]
everbloom-ssh show NAME
everbloom-ssh edit NAME [--host H] [--port N] [--user U] [--auth ...] [--key PATH] ...
everbloom-ssh remove NAME [--yes]
everbloom-ssh trust NAME [--fingerprint SHA256:...]   explicit host-key trust
everbloom-ssh verify NAME                  check host key (no login)
everbloom-ssh connect NAME [--command CMD] interactive shell, or one command
everbloom-ssh exec NAME CMD...             run command, exit with its status
everbloom-ssh keygen [--type ed25519|rsa] [--out PATH] [--bits 3072]
                      [--passphrase] [--comment TEXT] [--overwrite]
everbloom-ssh keys list
everbloom-ssh keys pub PATH [--out FILE]
everbloom-ssh keys import SRC [--dest PATH] [--overwrite]
everbloom-ssh keys install-help PATH [--user U] [--host H]
everbloom-ssh sftp NAME ls [PATH]
everbloom-ssh sftp NAME stat PATH
everbloom-ssh sftp NAME upload LOCAL REMOTE
everbloom-ssh sftp NAME download REMOTE LOCAL
everbloom-ssh sftp NAME mkdir PATH
everbloom-ssh sftp NAME rename OLD NEW
everbloom-ssh sftp NAME rm PATH [--recursive] [--yes]
everbloom-ssh forward local NAME --local-port L --remote-host H --remote-port R [--bind 127.0.0.1]
everbloom-ssh forward remote NAME --remote-port R --local-host H --local-port L [--bind 127.0.0.1]
everbloom-ssh logs [--limit N] [--profile NAME] [--clear --yes]
everbloom-ssh config show|path|init
everbloom-ssh config set default_timeout|default_keepalive SECONDS
everbloom-ssh tui | gui | version
```

Examples:

```bash
everbloom-ssh exec myserver uname -a
everbloom-ssh connect myserver --command "df -h"
everbloom-ssh sftp myserver upload ~/notes.txt /home/alice/
everbloom-ssh sftp myserver ls /home/alice
everbloom-ssh forward local myserver --local-port 8080 --remote-host 127.0.0.1 --remote-port 80
```

Forwarding sessions run in the foreground until Ctrl-C, which stops them safely (remote forwards are cancelled on the server).

## TUI (White Lily dashboard)

Launch with `everbloom-ssh` on a terminal or `everbloom-ssh tui`.

- **Dashboard** — profile sidebar, connection status, password/passphrase fields (password-masked, cleared after each attempt, never stored), connect/disconnect/reconnect, run-command box with output log.
- **SFTP** — remote path browser (table), mkdir, upload/download, delete with two-press confirmation.
- **Forward** — local forwarding controls with live session log; stop-all button.
- **Keys** — generate Ed25519/RSA keys, list keys, view public key + install instructions.
- **History** — connection history table.
- **Settings** — config locations and defaults.
- Shortcut: `Ctrl+Q` quits. All SSH work runs in thread workers; the UI never blocks on the network.

## GUI (Linux desktop)

`everbloom-ssh gui` (after `bash install_linux.sh --gui`). Dashboard with profile list, terminal panel, SFTP browser, forwarding controls, key manager, connection logs, and a light/dark theme toggle. A desktop launcher is installed to `~/.local/share/applications/everbloom-ssh.desktop`.

## Configuration & storage

Default config dir: `~/.config/everbloom-ssh/` (override with `$EVERBLOOM_SSH_HOME`). Created with mode `0700`; existing files are never overwritten by installers or `config init`.

| File | Contents | Mode |
|---|---|---|
| `profiles.json` | Server profiles (no secrets) | 0600 |
| `known_hosts` | Trusted host keys | 0600 |
| `history.jsonl` | Connection history (sanitised) | 0600 |
| `settings.json` | Non-secret defaults | 0600 |
| `keys/` | Generated private keys (+ `.pub`) | 0700 dir, 0600 keys |
| `everbloom-ssh.log` | Redacted diagnostics | 0600 |

## Architecture

```
everbloom_ssh/
  core/          config paths/permissions, typed errors, White Lily theme
  security/      strict host-key verification, key generation/import
  connections/   Paramiko engine: auth (password/key/agent), exec, shell
  profiles/      ServerProfile model + atomic JSON store
  sftp/          list/stat/upload/download/mkdir/rename/delete (+progress)
  forwarding/    local (-L) and remote (-R) forwarding sessions
  logging/       connection history + secret redaction
  ui/            tui.py (Textual), gui.py (PySide6, Linux desktop)
  cli.py         argparse CLI (all commands above)
  app.py         shared entry point
```

SSH logic depends on nothing UI-shaped: CLI, TUI and GUI all call the same core classes.

## Tests

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest tests/ -q
```

The suite includes unit tests (profiles, host keys, keys, redaction/history, CLI) and an **integration test that runs a real local Paramiko SSH server on 127.0.0.1** — unknown/changed host-key refusal, trust flow, exec + exit codes, wrong-password rejection, SFTP roundtrip, and local forwarding through the tunnel to a local echo server. No external network or system `sshd` needed. See [docs/INTEGRATION_TESTING.md](docs/INTEGRATION_TESTING.md) for also testing against a real OpenSSH server.

## Uninstall

```bash
bash uninstall.sh                # removes .venv + launcher, KEEPS your config
bash uninstall.sh --purge-config # also deletes ~/.config/everbloom-ssh
```

Your existing keys in `~/.ssh` are never touched by installers or uninstallers.

## Documentation

- [docs/SECURITY.md](docs/SECURITY.md) — security model, credential handling, limitations
- [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) — Termux native-deps, host-key and auth debugging, forwarding issues
- [docs/INTEGRATION_TESTING.md](docs/INTEGRATION_TESTING.md) — test suite + testing against a real sshd

## License

MIT — see [LICENSE](LICENSE). Developed by **Everbloom Kingdom**.

🌸 *One Kingdom. Every Cookie. One Everlasting Bloom.*
