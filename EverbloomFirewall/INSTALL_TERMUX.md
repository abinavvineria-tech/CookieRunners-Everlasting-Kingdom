# Termux Setup — Everbloom Firewall / CRU Guard

Cookie Runners United
*One Run. One Dream. One Secure Kingdom.*

This guide takes you from a fresh Termux install to a working CRU Guard.

---

## 1. Prerequisites

CRU Guard needs Python 3 and (optionally, but recommended) Gum for the
interactive menus.

```bash
pkg update
pkg install python gum
```

Verify:

```bash
python3 --version      # expect 3.11 or newer
gum --version
```

Optional, used only to make the CLI output easier to read:

```bash
pkg install jq
```

> **Note about `gum` on Termux.** Some Termux builds of Gum fail with
> `unexpected argument /data/data/com.termux/files/usr/bin/gum` because the
> packaged binary appends its own path to the argument list. If `gum choose`
> errors like that, CRU Guard still works — the menus fall back to numbered
> plain-text prompts automatically. To fix Gum itself, rebuild it from source
> with Go.

---

## 2. Install CRU Guard

```bash
cd ~/Projects/crk_projects/CookieRunners-Everlasting-Kingdom/EverbloomFirewall
bash install.sh
```

The installer prints a summary when it finishes.

Confirm the command is available:

```bash
cruguard --version
```

If you get `cruguard: command not found`, add `$PREFIX/bin` to your `PATH`:

```bash
echo 'export PATH="$PREFIX/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc
```

For Zsh, use `~/.zshrc` instead.

---

## 3. Make sure your shell is Zsh

CRU Guard's launcher is written for a POSIX-like shell and works under Zsh,
Bash, and `sh`. Zsh is the recommended shell for the Everbloom ecosystem.

```bash
pkg install zsh
chsh          # or: command zsh
```

Log out and back in so the change takes effect.

---

## 4. First run

```bash
cruguard status
```

You should see the Everbloom banner and a table of your managed services.
Nothing is changed by this command.

Open the interactive menu:

```bash
cruguard menu
```

---

## 5. Choose a profile

### Cookie Runners United (collaborative)

Keeps Gitea and SSH reachable on your local network so the squad can work
together, while development servers stay bound to the device.

```bash
cruguard --dry-run profile apply cru     # preview
cruguard profile apply cru                # apply
```

### Native Termux (device-local lockdown)

Everything on localhost. The strictest posture — use this on a personal
device or on untrusted Wi-Fi.

```bash
cruguard --dry-run profile apply termux
cruguard profile apply termux
```

---

## 6. Restart the services you changed

CRU Guard edits configuration files. It never stops or restarts your
services, so the new binding takes effect only after a restart.

For a Gitea managed by `runsv`/`sv`:

```bash
sv restart gitea
```

For the Termux SSH server:

```bash
sv restart sshd
```

Then confirm:

```bash
cruguard status
cruguard monitor
```

`cruguard status` reports drift when the observed scope does not match the
policy; `cruguard monitor` shows what is actually reachable right now.

---

## 7. Optional — monitor continuously

```bash
cruguard monitor --watch --interval 10
```

Press `Ctrl+C` to stop. Each scan is written to the audit trail.

---

## 8. Optional — run it on a schedule

CRU Guard can be run from `termux-job-scheduler` so the status is checked
periodically.

```bash
pkg install termux-api
termux-job-scheduler --period 3600 --script "$HOME/bin/cruguard-status.sh"
```

Create `~/bin/cruguard-status.sh`:

```bash
#!/data/data/com.termux/files/usr/bin/bash
cruguard --json monitor > "$HOME/.everbloom/firewall/logs/monitor-latest.json"
```

---

## 9. Where things live

| What | Where |
|---|---|
| The `cruguard` command | `$PREFIX/bin/cruguard` |
| The engine | `$PREFIX/share/everbloom-firewall/` |
| Your configuration | `~/.everbloom/firewall/` |
| Rules | `~/.everbloom/firewall/rules.json` |
| Audit logs | `~/.everbloom/firewall/logs/audit-YYYY-MM-DD.jsonl` |
| Backups | `~/.everbloom/firewall/backups/` |
| Example profiles | `$PREFIX/share/everbloom-firewall/policies/` |

---

## 10. Upgrading

Re-run the installer. It backs up the existing installation first and never
overwrites your `rules.json` or `config.json`:

```bash
bash install.sh
```

Your configuration survives the upgrade.

---

## 11. Uninstalling

```bash
bash uninstall.sh            # remove the tool, keep your configuration
bash uninstall.sh --purge    # also remove configuration (a backup is taken)
```

Your running services are never stopped or modified by the uninstaller.

---

## 12. Troubleshooting

**`cruguard: the CRU Guard engine could not be located.`**
Reinstall with `bash install.sh`.

**`cruguard: python3 was not found.`**
`pkg install python`, then open a new shell.

**Menus fall back to plain text.**
Gum needs a real TTY. This happens when output is piped or you are over SSH
without a terminal. It is expected behaviour, not an error.

**`cruguard monitor` shows a service exposed but `status` says it is denied.**
The service is probably still running with its old binding. Restart it.

**A service is missing from the status table.**
CRU Guard only manages Gitea, the Termux SSH server, and development servers.
Other apps running outside Termux are out of scope — see the limitations
section of the README.

---

**Everbloom Firewall — CRU Guard**
Cookie Runners United
*One Run. One Dream. One Secure Kingdom.* 🌸🍪
