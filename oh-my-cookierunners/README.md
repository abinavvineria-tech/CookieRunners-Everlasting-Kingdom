# Oh My CookieRunners (OMCR) 🌸🍪

Universal configuration manager for Cookie Runners, inspired by Oh My Zsh,
Oh My Posh and Oh My Hermes.

> **Motto:** One Run. One Dream. One United.
> **Default profile:** Everbloom
> **Heart:** PureLily — White Lily Cookie + Pure Vanilla Cookie

## Target environment

- Android 14 + Termux (native, no root)
- Python 3.14 (stdlib-first; Rich + PyYAML optional but recommended)
- ARM64
- Hermes Agent, Pi Coding Agent, OpenCode
- Zsh, Xonsh, Neovim

## Project layout

```
oh-my-cookierunners/
├── omcr.py               # CLI entry point
├── install.sh            # Universal, reversible installer
├── README.md
├── core/
│   ├── ui.py             # Everbloom visual identity (Rich + ANSI fallback)
│   ├── config_manager.py # ~/.omcr/config.json (JSON, optional YAML)
│   ├── backup_manager.py # Timestamped backups; never deletes originals
│   ├── profile_manager.py# Profile switching (everbloom/developer/minimal)
│   ├── plugin_manager.py # Plugins + built-in marketplace
│   └── installer.py      # Universal installer logic
├── adapters/
│   ├── hermes/           # Hermes Agent (config.yaml, profile.yaml; secrets redacted)
│   ├── pi/               # Pi Coding Agent (settings.json, themes/)
│   ├── opencode/         # OpenCode (service.json, agents/)
│   ├── xonsh/            # Xonsh (~/.xonshrc)
│   ├── neovim/           # Neovim (~/.config/nvim)
│   └── zsh/              # Zsh (~/.zshrc)
├── profiles/
│   ├── everbloom/        # Default: PureLily-centered, royal blue/gold/white
│   ├── developer/        # All adapters + dev plugins
│   └── minimal/          # Hermes only, no plugins
├── plugins/
│   ├── lily-assistant/   # PureLily-focused assistant commands
│   ├── cookie-run-tools/ # Cookie Run kingdom & event tooling
│   └── everbloom-theme/  # Everbloom theme assets
├── themes/
│   └── everbloom/        # theme.json (royal blue, gold, white, cherry)
├── commands/
├── tests/
└── docs/
```

## Design identity

Everbloom visual identity: **Royal Blue** (`#4169E1`), **Gold** (`#FFD700`),
**White** (`#FFFFFF`), **Cherry** (`#FF69B4`) blossom accents, beautiful
terminal typography via Rich (with a pure-ANSI fallback when Rich is absent).

## Safety

- Never requires root.
- Never overwrites existing configurations without `--approve`.
- Always creates a timestamped backup before modifications (`~/.omcr/backups/`).
- Never deletes Hermes, Pi or OpenCode data.
- Never exposes API keys or credentials (redacted on display).
- Dry-run mode supported on every command (`--dry-run`).
- Installation is reversible (`install.sh --undo` / `omcr install --undo`).

## Quick start

```bash
# Clone / place OMCR anywhere on your device
cd oh-my-cookierunners

# Dry-run: see what would happen, write nothing
bash install.sh --dry-run

# Install with the default Everbloom profile
bash install.sh --approve

# Or run the CLI directly
python3 omcr.py --help
```

## CLI commands

```
omcr install [everbloom]            Install OMCR (default profile: Everbloom)
omcr profile list                   List available profiles
omcr profile switch <name>          Switch active profile (--approve --dry-run)
omcr plugin list                    List plugins (marketplace + installed)
omcr plugin install <name>          Install a plugin (--approve --dry-run)
omcr plugin remove <name>           Remove a plugin (--approve --dry-run)
omcr theme list                     List available themes
omcr theme set <name>               Set active theme (--approve --dry-run)
omcr backup create [--label x]      Back up configs before changes
omcr backup list                    List backups
omcr restore <dir>                  Restore a backup (--approve --dry-run)
omc doctor                          Validate config + adapters + profiles
omcr update                         Check/apply safe updates
```

Global safety flags: `--dry-run`, `--approve`.

### Examples

```bash
python3 omcr.py install everbloom --approve
python3 omcr.py profile switch developer --approve
python3 omcr.py plugin install lily-assistant --approve
python3 omcr.py theme set everbloom --approve
python3 omcr.py backup create --label premigration --approve
python3 omcr.py doctor
```

## Profiles

- **everbloom** (default): PureLily-centered, all main adapters, `lily-assistant`
  + `everbloom-theme` plugins, royal-blue/gold/white theme.
- **developer**: all adapters (incl. Zsh), all three plugins, debug mode.
- **minimal**: Hermes adapter only, no plugins, low-resource friendly.

## Plugins (built-in marketplace)

- `lily-assistant` — PureLily-focused assistant commands (White Lily Cookie +
  Pure Vanilla Cookie). Adapter: Hermes.
- `cookie-run-tools` — Cookie Run kingdom & event tooling. Adapter: OpenCode.
- `everbloom-theme` — Everbloom theme assets. Adapter: Neovim.

Plugins are installed to `~/.omcr/plugins/installed/<name>/` and registered in
`~/.omcr/config.json`. Community marketplace registries can be added via
`~/.omcr/marketplace.json`.

## Adapters

OMCR discovers (read-only) and can safely write to:

| Adapter | Location | Notes |
|---------|----------|-------|
| Hermes | `~/.hermes/profiles/everbloom/` | `config.yaml`, `profile.yaml`; `.env` secrets never touched |
| Pi | `~/.pi/agent/` | `settings.json`, themes/ |
| OpenCode | `~/.config/opencode/` | `service.json`, agents/ |
| Xonsh | `~/.xonshrc` | Appends Everbloom block (never overwrites) |
| Neovim | `~/.config/nvim/` | Reports Everbloom theme availability |
| Zsh | `~/.zshrc` | Creates Everbloom prompt block |

## Running tests

```bash
cd oh-my-cookierunners
python3 -m unittest discover -s tests -v
```

## PureLily

PureLily = White Lily Cookie + Pure Vanilla Cookie. Both are equally important.
OG White Lily (original appearance/chapter) is honored and retired; Pure Vanilla
Cookie is never erased from PureLily.

---

🌸 One Kingdom. Every Cookie. One Everlasting Bloom. 🍪
