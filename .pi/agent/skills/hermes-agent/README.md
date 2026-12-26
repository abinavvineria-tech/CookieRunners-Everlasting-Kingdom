# Everbloom Cookie Name Checker

**One Kingdom. Every Cookie. One Everlasting Bloom.** 🌸🍪

A lightweight Python CLI tool that checks whether a given Cookie Run cookie name
exists in a local JSON cookie database. Built for the Everbloom Kingdom community
by **Captain Abinav**.

## Branding

- **Theme:** Everbloom Kingdom
- **Colors:** Royal Blue, Gold and White
- **Creator:** Captain Abinav
- **PureLily at heart:** White Lily Cookie + Pure Vanilla Cookie are both included
  and equally honoured in the database.

## Supported games

1. Cookie Run: Kingdom
2. Cookie Run: OvenSmash
3. Cookie Run: OvenBreak
4. Cookie Run: Witch's Castle

## Features

- Accept a cookie name from the user
- Search a JSON-based cookie database
- Case-insensitive name matching
- Partial name searches
- Spelling-variation (approximate) detection
- Displays the game(s) in which the cookie appears
- Distinguishes exact matches from approximate matches
- Informative message when no match is found (with an incompleteness disclaimer)
- Search multiple names at once
- Option to list all known cookies
- Easy database updating via cookies.json
- Error handling for missing or malformed databases
- No fabricated entries: every cookie in cookies.json is curated from official
  Cookie Run sources, and the database is explicitly incomplete

## Project files

| File | Purpose |
|------|---------|
| `main.py` | Application entry point |
| `cli.py` | Command-line interface, menus, coloured output |
| `database.py` | JSON database load/save and validation |
| `matcher.py` | Exact / partial / approximate matching logic |
| `cookies.json` | Cookie database (editable by the user) |
| `requirements.txt` | Dependency notes (stdlib only) |
| `README.md` | This file |
| `INSTALL_TERMUX.md` | Termux (Android) installation instructions |
| `EXAMPLE_RESULTS.md` | Example search output |

## Usage

### Interactive menu
```bash
python3 main.py
```

### Single search
```bash
python3 main.py "White Lily Cookie"
```

### Multiple searches
```bash
python3 main.py --names "Pure Vanilla Cookie,Strawberry Cookie,Unknown Cookie"
```

### List all known cookies
```bash
python3 main.py --list
```

### Show database source/info
```bash
python3 main.py --info
```

### Disable colours (e.g. logs, non-TTY)
```bash
python3 main.py --no-color "GingerBrave"
```

### Custom database path
```bash
python3 main.py --db /path/to/cookies.json "Cookie name"
```

## Updating the database

The database lives in `cookies.json`. To add or correct entries:

1. Open `cookies.json` in a text editor.
2. Add an object to the `cookies` array with these fields:
   - `name` (string, required) — primary cookie name
   - `games` (list of strings, required) — from: "Cookie Run: Kingdom",
     "Cookie Run: OvenBreak", "Cookie Run: OvenSmash", "Cookie Run: Witch's Castle"
   - `aliases` (list of strings, optional) — spelling variations or nicknames,
     e.g. ["OG Lily", "Eternal Lily", "Happi Lily"]
   - `source` (string, required) — official source attribution
   - `notes` (string, optional) — lore or status notes
3. Bump `metadata.version` and set `metadata.last_updated` to today's date.
4. Save and re-run the tool.

### Important: database incompleteness

This is a curated sample database — it is NOT exhaustive and does not contain
every cookie from any supported game.

**Do not interpret "NOT FOUND" as "the cookie does not exist in the game."**
A missing entry simply means the cookie has not been added to this local file
yet. Update `cookies.json` from official sources (Devsisters announcements,
official game sites, official patch notes) whenever you need broader coverage.

## Example output

See `EXAMPLE_RESULTS.md`.

## Requirements

- Python 3 (standard library only — no `pip install` needed)
- Works on Android Termux, Linux, macOS and Windows

## License

Community project by Captain Abinav for the Everbloom Kingdom. Free to use,
copy and extend. Please keep attribution intact.
