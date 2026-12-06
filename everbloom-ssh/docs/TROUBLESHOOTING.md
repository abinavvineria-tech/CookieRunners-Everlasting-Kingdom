# Everbloom SSH — Troubleshooting

## Termux installation problems

### PyNaCl fails to build (`memset_explicit` / libsodium errors)
PyNaCl's bundled libsodium does not compile on Android for recent versions. **Fix:** use Termux's native package, as `install_termux.sh` does:

```bash
pkg install -y python-pynacl python-cryptography openssh
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -e .
```

The `--system-site-packages` venv lets pip see the pkg-provided PyNaCl/cryptography and skip rebuilding them.

### `ImportError: ... cannot locate symbol "PyLong_Type"` (cryptography)
A pip-built cryptography wheel is broken on Termux's Python. Remove the pip copy from the venv and use the pkg version:

```bash
.venv/bin/pip uninstall -y cryptography
pkg install -y python-cryptography
.venv/bin/python -c "import cryptography; print(cryptography.__version__)"
```

### `everbloom-ssh` runs the wrong Python / ModuleNotFoundError
Do **not** run the app with a bare `python3` that resolves to some other environment (e.g. a Hermes venv). Use the project venv or the installed launcher:

```bash
.venv/bin/python -m everbloom_ssh version
everbloom-ssh version        # launcher installed by install_termux.sh
```

Reinstall cleanly if in doubt: `bash install_termux.sh`.

### `pkg` not found / not in Termux
`install_termux.sh` is only for Termux. On Ubuntu use `install_linux.sh`. `install.sh` auto-detects.

## Connection problems

### "Unknown host key ... Refusing to connect"
Expected behaviour for a first connection. Verify the fingerprint out of band, then:

```bash
everbloom-ssh trust myserver
everbloom-ssh verify myserver   # should now say "trusted"
```

### "Host key has CHANGED"
Investigate before doing anything: server reinstalled? DNS pointing elsewhere? Possible MITM? Compare the new fingerprint via your provider/server console (`ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`). Only if legitimate: delete the old line for that host from `~/.config/everbloom-ssh/known_hosts`, then `everbloom-ssh trust myserver` again. Everbloom SSH will never overwrite a trusted key automatically.

### Authentication failed
- Password auth: username correct? Caps Lock? Server allows password auth (`PasswordAuthentication yes` in sshd_config)?
- Key auth: is the **public** key installed on the server (`~/.ssh/authorized_keys`, mode 600, `~/.ssh` mode 700)? Does the profile point at the private key? Is the private key readable only by you (0600)? Test the same key with OpenSSH outside Everbloom SSH: `ssh -i <key> user@host` — if OpenSSH also fails, fix the server/key first.
- Passphrase-protected key: you will be prompted; an empty answer fails if the key is encrypted.

### Connection timed out / refused
Check host/port (`everbloom-ssh show NAME`), firewall/security-group rules, and that sshd is listening (`ss -lntp | grep ssh` on the server). Try `everbloom-ssh verify NAME` — it needs only TCP+SSH handshake, no login, and tells you reachability + host-key status.

## SFTP problems

- **"Operation unsupported" / subsystem failure**: the server's SFTP subsystem is disabled. OpenSSH: ensure `Subsystem sftp /usr/lib/openssh/sftp-server` (or internal-sftp) in `sshd_config` and restart sshd. Some appliances/jail shells disable SFTP entirely.
- Upload to a directory: give a trailing slash or the directory path and Everbloom SSH appends the local filename.
- Permission denied: check remote directory ownership/permissions.

## Forwarding problems

- **Local forward connects but data doesn't flow**: the server must permit direct-tcpip (`AllowTcpForwarding yes`, the default). Some hardened servers set `AllowTcpForwarding no` or restrict destinations (`PermittedOpen`).
- **Remote forward refused**: server needs `AllowTcpForwarding yes`; binding non-localhost addresses additionally needs `GatewayPorts`. Everbloom SSH binds `127.0.0.1` by default.
- Port already in use locally: choose another `--local-port`, or stop the other process (`ss -lntp`).

## TUI problems

- **TUI exits immediately / garbled**: run inside a real terminal with `TERM` set (default in Termux). The non-TTY fallback (`everbloom-ssh` piped) prints a dashboard summary instead of launching the TUI.
- Textual version issues: use the venv from the installer (`.venv/bin/python -m everbloom_ssh tui`).

## GUI problems

- **`PySide6 GUI unavailable`**: expected on Termux/Android. Use `everbloom-ssh tui`. On Ubuntu: `bash install_linux.sh --gui` or `.venv/bin/pip install -r requirements-gui.txt`.
- GUI opens then closes: run `everbloom-ssh gui` from a terminal to see the traceback; check `DISPLAY`/`WAYLAND_DISPLAY` in headless sessions.

## Where things live

```bash
everbloom-ssh config path     # config dir (~/.config/everbloom-ssh)
everbloom-ssh config show     # paths + settings (never secrets)
everbloom-ssh logs            # connection history (diagnostics)
```

Still stuck? Note the exact error, profile target (`show`), and whether `verify` passes — never share passwords, passphrases, or private keys.
