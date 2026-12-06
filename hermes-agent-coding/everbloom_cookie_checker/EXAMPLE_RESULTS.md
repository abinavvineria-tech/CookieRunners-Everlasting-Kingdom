# Example search results — Everbloom Cookie Name Checker

Below are sample outputs. Colours (Royal Blue / Gold / White) appear in the
terminal; here they are shown as plain text.

## 1. Exact match — single cookie

```
$ python3 main.py "White Lily Cookie"

╔════════════════════════════════════════════╗
║   Everbloom Cookie Name Checker   ║
║   One Kingdom. Every Cookie. One Bloom.   ║
║   by Captain Abinav                   ║
╚════════════════════════════════════════════╝

Cookie name: White Lily Cookie
Result: FOUND!  Exact match
Game: Cookie Run: Kingdom
Match type: Exact
Source: Cookie Run: Kingdom (Devsisters)
Note: Original White Lily Cookie appearance/chapter (OG Lily). Retired from gacha; story legacy preserved. PureLily partner.
Status: Available in database.
```

## 2. Exact match — Pure Vanilla Cookie (PureLily partner)

```
$ python3 main.py "Pure Vanilla Cookie"

Cookie name: Pure Vanilla Cookie
Result: FOUND!  Exact match
Game: Cookie Run: Kingdom
Match type: Exact
Source: Cookie Run: Kingdom (Devsisters)
Note: PureLily partner — White Lily Cookie + Pure Vanilla Cookie.
Status: Available in database.
```

## 3. Multiple names at once

```
$ python3 main.py --names "Pure Vanilla Cookie,Strawberry Cookie,Unknown Cookie"

Cookie name: Pure Vanilla Cookie
Result: FOUND!  Exact match
Game: Cookie Run: Kingdom
Match type: Exact
Status: Available in database.

Cookie name: Strawberry Cookie
Result: FOUND!  Exact match
Game: Cookie Run: Kingdom, Cookie Run: OvenBreak, Cookie Run: OvenSmash
Match type: Exact
Status: Available in database.

Cookie name: Unknown Cookie
Result: NOT FOUND!
No matching cookie was found in the available database.
This database is incomplete — the cookie may still exist in the game.
```

## 4. Partial match

```
$ python3 main.py "Lily"

Cookie name: Lily
Result: FOUND (approximate match)!  Closest match: White Lily Cookie
Game: Cookie Run: Kingdom
Match type: Approximate
Source: Cookie Run: Kingdom (Devsisters)
Note: Original White Lily Cookie appearance/chapter (OG Lily). Retired from gacha; story legacy preserved. PureLily partner.
Status: Available in database.
```

## 5. No match found (with incompleteness disclaimer)

```
$ python3 main.py "Totally Made Up Cookie"

Cookie name: Totally Made Up Cookie
Result: NOT FOUND!
No matching cookie was found in the available database.
This database is incomplete — the cookie may still exist in the game.
```

## 6. List all known cookies

```
$ python3 main.py --list

All known cookies in database
Source note: INCOMPLETE — curated sample database, NOT exhaustive...

  • Pure Vanilla Cookie  [Cookie Run: Kingdom]
  • White Lily Cookie (OG Lily, Eternal Lily, Happi Lily)  [Cookie Run: Kingdom]
  • GingerBrave  [Cookie Run: Kingdom, Cookie Run: OvenBreak, Cookie Run: OvenSmash]
  • Strawberry Cookie  [Cookie Run: Kingdom, Cookie Run: OvenBreak, Cookie Run: OvenSmash]
  • Chocolate Cookie  [Cookie Run: Kingdom, Cookie Run: OvenBreak, Cookie Run: OvenSmash]
  ...

Total entries: 26
```

## 7. Database information

```
$ python3 main.py --info

Everbloom Cookie Name Database — information
  Title:        Everbloom Cookie Name Database
  Creator:      Captain Abinav
  Version:      1.0.0
  Last updated: 2026-12-05
  Theme:        Everbloom Kingdom
  Source:       Curated from official Cookie Run titles...
  Supported games: Cookie Run: Kingdom, Cookie Run: OvenBreak, Cookie Run: OvenSmash, Cookie Run: Witch's Castle

Disclaimer: A cookie missing from this database does NOT mean the cookie is absent from the game...
```
