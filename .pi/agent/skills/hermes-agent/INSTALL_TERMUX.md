# Installation on Termux (Android)

The Everbloom Cookie Name Checker is pure Python 3 standard library — no
compilation, no `pip install`, no external packages.

## Step 1 — Update Termux packages
```bash
pkg update && pkg upgrade
```

## Step 2 — Install Python
```bash
pkg install python
```

## Step 3 — Get the project
Create the project folder and place the files inside it:

```bash
mkdir -p ~/everbloom_cookie_checker
cd ~/everbloom_cookie_checker
```

Then create `main.py`, `cli.py`, `database.py`, `matcher.py`, `cookies.json`,
`requirements.txt`, `README.md` and `EXAMPLE_RESULTS.md` in this folder
(e.g. copy them from your computer via `termux-setup-storage` / USB, or write
them with a text editor such as `nano`).

## Step 4 — Run
```bash
cd ~/everbloom_cookie_checker
python3 main.py
```

Or search directly:
```bash
python3 main.py "White Lily Cookie"
```

## Tips for Termux

- Colours render best in the default Termux terminal. Use `--no-color` if output
  looks garbled in another terminal app.
- `python3` is the command name on Termux (not `python`).
- The database file `cookies.json` lives next to `main.py`; edit it with
  `nano cookies.json` to add or correct cookies.

## Uninstall

```bash
rm -rf ~/everbloom_cookie_checker
```
