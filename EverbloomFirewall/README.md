# Everbloom Firewall — CRU Guard

**One Run. One Dream. One Secure Kingdom.**

A user-space firewall *management* system for native Termux on Android (ARM64).
Cookie Runners United.

---

## Read this first — what CRU Guard is and is not

CRU Guard is a **user-space service exposure manager**. It is inspired by UFW,
and it manages the same kind of thing UFW manages (which services may be
reachable), but on Android it must work *without root*, which changes what is
physically possible.

| CRU Guard **does** | CRU Guard **does not** |
|---|---|
| Manage per-service bind policies (localhost / LAN / all interfaces) | Filter network packets |
| Rewrite the bind address of managed services (Gitea, sshd) | Provide system-wide Android firewall protection |
| Detect real LAN exposure with active TCP probes | Modify Android's network stack |
| Default managed services to deny until approved | Block an app that ignores its configuration |
| Keep a tamper-evident audit trail | Replace the Android VPN / netd firewall |
| Back up before every policy change | Run `iptables`, `nftables`, or any privileged command |

**CRU Guard never claims to protect your whole device.** Android's own
firewall lives in a privileged `netd` process. Without root, a Termux app
cannot touch it, and CRU Guard does not try. What it *can* do — and what it
does — is make sure the services you run in Termux are not exposed further
than you intend.

CRU Guard also never stops or restarts a service. It edits configuration and
tells you a restart is required. Restarting your Gitea or SSH server is your
decision.

---

## Installation

```bash
cd EverbloomFirewall
bash install.sh
```

The installer:

* installs the engine to `$PREFIX/share/everbloom-firewall`
* installs the `cruguard` command to `$PREFIX/bin/cruguard`
* creates `~/.everbloom/firewall/` with `0700` permissions
* **backs up any existing installation** before replacing it
* **never overwrites** an existing `rules.json` or `config.json`

Requirements:

```bash
pkg install python gum
```

`gum` powers the interactive menus. Without it, every menu falls back to a
numbered plain-text prompt — nothing breaks.

To uninstall:

```bash
bash uninstall.sh            # removes the tool, keeps your configuration
bash uninstall.sh --purge    # also removes configuration (after a backup)
```

---

## Commands

| Command | Purpose |
|---|---|
| `cruguard enable` | Enable enforcement and apply the current policy |
| `cruguard disable` | Disable enforcement (running services are untouched) |
| `cruguard status` | Show protection status, observed vs. desired scope |
| `cruguard allow` | Allow a service scope |
| `cruguard deny` | Deny a service scope |
| `cruguard delete` | Delete a rule by id |
| `cruguard rules` | List active rules |
| `cruguard monitor` | Probe services and report LAN exposure |
| `cruguard audit` | Show the audit trail (`--verify` checks the hash chain) |
| `cruguard reset` | Reset rules and state to the secure defaults |
| `cruguard profile` | `list` / `show` / `apply` a security profile |
| `cruguard menu` | Open the interactive Everbloom menu (also the default) |
| `cruguard backup` | Create a timestamped backup |
| `cruguard restore` | List or restore backups |

### The `run.sh` launcher

If you prefer not to install anything globally, use the launcher in this
project directory:

```bash
./run.sh                  # interactive Everbloom menu
./run.sh status           # any cruguard command passes straight through
./run.sh monitor
./run.sh profile apply cru

./run.sh doctor           # check the environment
./run.sh install          # install CRU Guard
./run.sh uninstall        # remove CRU Guard
./run.sh test             # run the test suite
./run.sh help             # launcher help
./run.sh --help           # full cruguard command list
```

`run.sh` prefers the engine in this directory, so your edits take effect
immediately; if it is missing it falls back to the installed copy. It never
requires root and never stops a service.

Global flags:

```
--dry-run     show what would change, change nothing
--json        machine-readable output
--no-color    disable ANSI colours
--no-tui      disable interactive menus
--home DIR    use a different configuration directory
```

### Examples

```bash
cruguard status
cruguard profile list
cruguard profile show cru
cruguard profile apply cru
cruguard allow gitea --scope lan --ports 3000,2222 --note "CRU collaboration"
cruguard deny devserver --scope localhost --ports 3000,5000,5173,8000,8080
cruguard rules
cruguard delete r-0003
cruguard monitor
cruguard monitor --watch --interval 10
cruguard audit --limit 20
cruguard audit --verify
cruguard reset --yes
```

---

## How the policy engine works

### Scopes

| Scope | Meaning | Gitea becomes | sshd becomes |
|---|---|---|---|
| `localhost` | Local device only | `HTTP_ADDR = 127.0.0.1` | `ListenAddress 127.0.0.1` |
| `lan` | Reachable on the local network | `HTTP_ADDR = 0.0.0.0` | `ListenAddress 0.0.0.0` |
| `any` | All interfaces | `HTTP_ADDR = 0.0.0.0` | `ListenAddress 0.0.0.0` |

### Evaluation order

1. A matching **deny** rule wins over any allow rule.
2. Among matching **allow** rules, the most permissive scope wins.
3. A service with **no matching rule** is *unmanaged* — CRU Guard leaves it
   completely alone. It is not silently reconfigured.
4. A service that *is* managed but has no rule for a given port falls back to
   the **default deny** posture for anything not explicitly approved.

### Default deny

Explicitly managed services default to `localhost` until you approve
something wider. A newly installed CRU Guard does not open anything.

### Dry run

Every mutating command supports `--dry-run`. It performs the full validation
and prints the intended change without writing a single byte:

```bash
cruguard --dry-run profile apply termux
```

---

## Security profiles

| Profile | Purpose |
|---|---|
| `cru` | **Cookie Runners United** — Gitea and SSH reachable on the LAN for squad collaboration; development servers stay local |
| `termux` | **Native Termux lockdown** — everything bound to localhost; the strictest posture for a personal device or untrusted Wi-Fi |
| `dev-local` | Development servers on loopback only |

```bash
cruguard profile list
cruguard profile show cru
cruguard profile apply cru
```

Applying a profile backs up the current configuration first, writes the
rules, then applies the resulting bind scopes to the managed services.

Profiles are plain JSON in `policies/` and in
`~/.everbloom/firewall/profiles/`. Edit, review, and copy them freely.

---

## Managed services

### Gitea

* Config: `~/.config/gitea/app.ini` (or `~/.everbloom-gitea/config/app.ini`)
* Controlled key: `HTTP_ADDR` in the `[server]` section
* Also monitored: the built-in SSH server on port `2222`

### Termux SSH server

* Config: `$PREFIX/etc/ssh/sshd_config`
* Controlled key: `ListenAddress`
* Every rewrite is validated with `sshd -t` **before** it replaces the live
  configuration. An invalid configuration is refused, never written.

### Local development servers

CRU Guard cannot dictate how an arbitrary application binds. Development
servers (Flask, Django, Vite, Node…) are therefore **monitored and reported**
rather than reconfigured: `cruguard monitor` probes the common development
ports and tells you if any of them is reachable from the LAN.

---

## Monitoring, and an honest note about detection

On this device Android mounts `/proc` with `hidepid=invisible`, so
`/proc/net/tcp` is unreadable, netlink `ss` is denied, and `lsof`/`netstat`
cannot enumerate sockets. CRU Guard therefore measures exposure with **active
TCP probes**: it connects to each managed port on `127.0.0.1` and on every
local IPv4 address, and reports where the service actually answers.

That is a direct answer to the question that matters — *"can someone on my
Wi-Fi reach this right now?"* — and it reflects live runtime state rather
than a stale configuration file.

The trade-off is that a probe only finds ports CRU Guard knows about. Add
your own ports to a rule and they will be monitored too.

---

## Files and layout

```
~/.everbloom/firewall/
├── config.json          engine configuration          (0600)
├── rules.json           the structured rule set        (0600)
├── state.json           enabled/disabled + active profile
├── logs/
│   └── audit-YYYY-MM-DD.jsonl    timestamped audit trail
├── backups/
│   └── backup-YYYYMMDD-HHMMSS/   timestamped backups
├── profiles/            your own profile definitions
├── services/            service state
└── wrappers/            launch helpers for dev servers
```

### Rules format

```json
{
  "schema_version": 1,
  "rules": [
    {
      "id": "r-0001",
      "service": "gitea",
      "action": "allow",
      "scope": "lan",
      "ports": [3000, 2222],
      "protocol": "tcp",
      "profile": "cru",
      "enabled": true,
      "note": "Gitea web reachable on the LAN for squad collaboration",
      "created_at": "2026-12-06T10:30:00+05:30",
      "updated_at": "2026-12-06T10:30:00+05:30"
    }
  ]
}
```

Every rule is validated before it is accepted: the service name must match
`[a-z0-9][a-z0-9._-]{0,63}`, the action and scope must be known values, and
ports must be integers between 1 and 65535 with no duplicates.

### Audit trail

Each entry records the timestamp, actor, action, target, result, and a
SHA-256 hash chained to the previous entry. `cruguard audit --verify`
recomputes the chain and reports any tampering.

**Secrets never reach the log.** Values under sensitive keys (`password`,
`token`, `secret`, `api_key`, `authorization`, `cookie`, …) are replaced
with `***REDACTED***`, and long opaque blobs are masked.

---

## Backups and restore

A backup is taken automatically **before every policy change** and before
every restore.

```bash
cruguard backup --label "before experiment"
cruguard restore                 # list backups
cruguard restore backup-20261206-103000
```

Backups contain CRU Guard's own configuration plus snapshots of the service
configuration files it manages. Restoring takes a fresh backup of the current
state first, so a restore is itself reversible.

---

## Testing

```bash
bash tests/run_tests.sh
```

The suite has two stages:

* **96 unit and integration tests** — rule validation, policy evaluation,
  audit redaction and hash chain, backup/restore, monitor probing, service
  adapters, and the CLI end-to-end.
* **7 live Gum tests** — the real widgets driven through a pseudo-terminal.

Every test uses an isolated temporary configuration directory. The suite
never touches your real `~/.everbloom/firewall`.

```bash
python3 -m unittest discover -s tests -v -p 'test_*.py'
python3 -m unittest discover -s tests -v -p 'verify_*.py'
```

---

## Troubleshooting

**The menu does not appear.**
Gum needs a real terminal. If you are piping output, or running over SSH
without a TTY, CRU Guard falls back to plain-text prompts automatically. Use
`--no-tui` to force the fallback.

**A service still answers on the LAN after changing its scope.**
CRU Guard edits configuration; it never restarts your services. Restart the
service yourself (for example `sv restart gitea`) for the change to take
effect. `cruguard status` reports this as drift.

**`sshd` refuses the new configuration.**
The staged configuration is validated with `sshd -t` before it is installed.
If it fails, CRU Guard refuses the write and leaves the original in place.

**`cruguard: command not found`.**
`$PREFIX/bin` must be on your `PATH`. Run `echo $PREFIX` and confirm that
`$PREFIX/bin` is included, then open a new shell.

**Everything looks exposed.**
Run `cruguard monitor` for the live picture and `cruguard status` for the
policy view. Remember that CRU Guard manages the services you tell it about —
it cannot see apps running outside Termux.

---

## Project layout

```
EverbloomFirewall/
├── cruguard                 CLI launcher (Zsh-friendly)
├── install.sh
├── uninstall.sh
├── README.md
├── INSTALL_TERMUX.md
├── src/everbloom_firewall/
│   ├── cli.py               argparse command dispatch
│   ├── ui.py                Gum integration + plain-text fallbacks
│   ├── theme.py             Royal Blue / Gold / White palette and artwork
│   ├── rules.py             rule model, validation, JSON persistence
│   ├── policy.py            the decision engine
│   ├── services.py          service adapters (Gitea, sshd, dev servers)
│   ├── monitor.py           active TCP exposure probing
│   ├── profiles.py          CRU / Termux / dev-local profiles
│   ├── backup.py            timestamped backup and restore
│   ├── audit.py             tamper-evident audit log with redaction
│   └── paths.py             filesystem layout
├── config/config.json       engine configuration template
├── policies/                example security policies
└── tests/                   the test suite
```

---

## Security limitations — the honest list

1. **No packet filtering.** CRU Guard does not filter traffic. A service that
   ignores its configuration will remain reachable.
2. **No system-wide protection.** Android's firewall belongs to a privileged
   `netd` process. CRU Guard cannot and does not touch it. Apps outside
   Termux are entirely out of scope.
3. **Configuration changes need a restart.** CRU Guard writes configuration;
   it never stops or restarts services. Until you restart, the old binding
   remains live.
4. **Development servers are advisory only.** CRU Guard cannot rewrite an
   arbitrary application's bind settings; it reports their exposure.
5. **Probes only find known ports.** Exposure detection is limited to the
   ports in your rules and the built-in service list.
6. **Single user.** Everything runs as your Termux user. There is no
   privilege separation between CRU Guard and the services it manages.
7. **Local configuration is not encrypted.** `rules.json` is `0600`, but the
   files are on the device's storage — use full-disk encryption if that
   matters to you.
8. **`script(1)` is required for the Gum interface.** Without it, the
   interactive widgets fall back to plain text.

---

**Everbloom Firewall — CRU Guard**
Cookie Runners United
*One Run. One Dream. One Secure Kingdom.* 🌸🍪
