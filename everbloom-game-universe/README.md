# 🌸 Everbloom Game Universe

One Kingdom. Every Cookie. One Everlasting Bloom.

A complete multi-game ecosystem by Everbloom Game Studio: five games, one shared
dashboard, shared player progression (XP, levels, petals, bloom crystals,
characters, achievements, inventory, saves, leaderboards), delivered for web
and Android, with a Sekai edition of the flagship runner.

Design: royal blue `#0b2a6f` · gold `#c9a227` · white, magical flowers,
responsive + accessible controls (44px+ touch targets, keyboard play,
reduced-motion / colour-blind settings honoured by the dashboard).

## Games

| Game | Package | How to play |
|---|---|---|
| **Everbloom: The Great Run** | `packages/games/great-run` | 2D endless runner. Phaser 3 renderer over a pure TS engine. Space/tap = jump brambles, ↓/S = slide under golden arches, collect 🌸 petals |
| **Everbloom Kingdom** | `packages/games/kingdom` | Kingdom-building sim. Build gardens/markets/halls/libraries, hold festivals, end seasons. 12 seasons per reign; finish happy (≥60) to win |
| **Everbloom Adventures** | `packages/games/adventures` | Fantasy RPG. Turn-based duels across Bloomwood → Star Ruins → Dusk Spire, claim 2 relics, defeat the Dusk Warden |
| **Cookie Runners United** | `packages/games/cru-football` | Football tournament. Pick attacking/balanced/defensive tactics, top the group, win the semi-final and the cup final |
| **Everbloom Originals** | `packages/games/originals` | Expandable concept platform. First concept **Petal Catch** is playable (canvas, mouse/touch/←→); Bloom Memory & Star Chart are registered concept slots |

Every finished session posts a `SessionResult` to the shared progression API —
XP, petals, achievements and leaderboards update across all games for your account.

## Quick start

Requirements: Node ≥ 22.5 (uses built-in `node:sqlite`). On Termux: `pkg install nodejs-lts` (or your usual Node).

```bash
cd everbloom-game-universe
npm install
npm run build        # core + server + dashboard (games build via dashboard refs)
npm start            # API + built dashboard on http://127.0.0.1:4319 (PORT env to change)
```

Open the URL, register an account, pick a game in the Launcher, play.
Dev mode (hot reload): `npm run dev` (API, port 4319) + `npm run dev:dashboard` (Vite, port 5174, proxies `/api`).

## Dashboard sections

Launcher (all 5 games) · Character Collection (unlock with level/petals) ·
Achievements & rewards · Leaderboards (per game + difficulty) · Inventory
(equip/consume) · Save/Load slots · Settings & accessibility · Builds &
Publishing status · Players directory.

## Architecture (modular monorepo, npm workspaces)

```
packages/core        Shared domain: catalog, progression maths, characters,
                     achievements, inventory, saves, leaderboards, theme tokens
packages/server      Node.js HTTP API + SQLite (node:sqlite), token auth,
                     serves the built dashboard too (EVERBLOOM_STATIC_DIR)
packages/dashboard   React 19 + TypeScript + Vite UI (lazy-loads each game)
packages/games/*     One workspace per game: pure TS engine + mount() UI
                     (Phaser 3 for The Great Run, Canvas/DOM for the others)
sekai/               Single-file Sekai HTML edition of The Great Run
android/             Capacitor Android project (generated; signed via env vars)
docs/                SEKAI.md, PUBLISHING.md, sekai/ research notes
scripts/             capacitor-sync.mjs, build-apk.mjs, sekai-client.mjs, setup-android-sdk.sh
```

Each game engine is pure and headless-testable (`step(state, input, dt)`);
renderers (Phaser/canvas/DOM) only draw state and forward input.

## Tests

```bash
npm test             # Vitest: core domain + API + all 5 game engines
npm run typecheck    # tsc -b across workspaces (via per-package typecheck too)
```

## Sekai edition

`sekai/everbloom-great-run.html` is a self-contained, mobile-first edition of
The Great Run uploaded to Sekai as a **private draft** (not published — see
`docs/SEKAI.md` for IDs, links, checks, and how to publish when you approve).

## Web deployment (Vercel)

`vercel.json` builds the dashboard (`npm run build` → `packages/dashboard/dist`)
as a static site with SPA fallback. The dashboard talks to the API at
`VITE_API_BASE_URL` (set at build time) or same-origin `/api` when served by
the Node server. Deploy: import this repo in Vercel, or run `npx vercel --prod`
after setting the API URL env var. Publishing publicly always needs your
explicit approval — see `docs/PUBLISHING.md`.

## Android (Capacitor)

```bash
npm run android:sync           # build dashboard + cap sync android
npm run android:build          # signed release APK (needs signing env, see PUBLISHING.md)
npm run android:build -- --debug   # debug APK via build-apk.mjs flag: node scripts/build-apk.mjs --debug
```

Signing secrets live **only** in environment variables / a keystore outside
the repo. Nothing secret is committed.

## Status (honest)

- ✅ Core, API, dashboard build, all 5 game engines + mounts, 103 tests passing, live API+UI smoke test on port 4319
- ✅ Sekai private draft created (`draft_ready`, zero Flash findings)
- ⏳ Signed release APK: full pipeline built on this device (keystore generated outside the repo, signing via env vars) but failed at Google's x86_64-only `aapt2` on Termux ARM — run the same command on x86_64 or use `.github/workflows/everbloom-android-release.yml` (see `docs/PUBLISHING.md`)
- ⏳ Vercel production deployment: config ready; requires your Vercel account/approval to go live

Never mark an unfinished feature as complete. — Everbloom Game Studio 🌸🍪
