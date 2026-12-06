# Publishing — Vercel, Android APK, Sekai

Approval rule (from the project brief): **obtain approval before publishing
publicly or performing irreversible actions.** Nothing in this repo publishes
itself. Secrets/signing keys are never committed (see `.gitignore`, `.env.example`).

## 1. Web on Vercel (static dashboard)

`vercel.json` at the repo root:

- install: `npm install`
- build: `npm run build` (core → server → dashboard)
- output: `packages/dashboard/dist`, SPA rewrite to `index.html`

The Node API (`packages/server`, `node:sqlite`) is not a Vercel function; host
it on any Node ≥22.5 runtime (Termux, a small VPS, Fly/Render/etc.), then set
`VITE_API_BASE_URL=https://<your-api-origin>` in Vercel env **before** building
so the deployed dashboard calls your API. Same-origin deploys (API serving the
static dist, `npm start`) need no env var.

Deploy when approved:

```bash
npx vercel --prod   # from everbloom-game-universe/, after `vercel link`
```

## 2. Android APK (Capacitor 6, appId `com.everbloom.gameuniverse`)

Prereqs: JDK 17+, Android SDK platform 34 + build-tools 34.
On Termux: `bash scripts/setup-android-sdk.sh` (installs into `~/android-sdk`).

### Signing key (generate ONCE, keep outside the repo)

```bash
mkdir -p ~/.everbloom-signing && chmod 700 ~/.everbloom-signing
keytool -genkeypair -v \
  -keystore ~/.everbloom-signing/everbloom-release.jks \
  -alias everbloom -keyalg RSA -keysize 2048 -validity 10000 \
  -dname "CN=Everbloom Game Universe,OU=Everbloom Game Studio,O=Everbloom,C=IN"
chmod 600 ~/.everbloom-signing/everbloom-release.jks
```

Export (your shell only — stored in `~/.everbloom-signing/signing.env` mode 600 on the dev device):

```bash
set -a; . ~/.everbloom-signing/signing.env; set +a
export ANDROID_HOME=$HOME/android-sdk
```

`android/app/build.gradle` reads `EVERBLOOM_KEYSTORE_PATH`,
`EVERBLOOM_KEY_ALIAS`, `EVERBLOOM_KEYSTORE_PASSWORD`, `EVERBLOOM_KEY_PASSWORD`
from the environment for the `release` signing config. There are no passwords
in the repo. Back the keystore up somewhere safe — losing it means future APKs
cannot update installed copies.

### Build

```bash
npm run android:sync     # dashboard build + npx cap sync android
npm run android:build    # scripts/build-apk.mjs -> signed release APK + apksigner verify
node scripts/build-apk.mjs --debug   # unsigned-debug APK for quick device tests
```

Output: `android/app/build/outputs/apk/release/app-release.apk`
(the script prints `APK_READY=<path> SIZE_BYTES=<n>` and runs `apksigner verify`).

### Recorded result on this Termux device (2026-12-06)

The full pipeline ran on Termux (JDK 17, SDK platform/build-tools 34,
Capacitor 6.2.4, keystore generated at `~/.everbloom-signing/` mode 600):
dashboard build → `cap sync` → Gradle 8.2.1 → dependency resolution all
succeeded. The build then failed at resource compilation:

```
AAPT2 aapt2-8.2.1-10154469-linux Daemon #0: Daemon startup failed
BUILD FAILED
```

Google ships `aapt2` only as an **x86_64** Linux binary; it cannot execute on
Termux (`android-arm64`). This is a host limitation, not a project defect.
Two network notes from the attempt: `services.gradle.org` downloads timed
out repeatedly here, so `android/gradle/wrapper/gradle-wrapper.properties`
points at the Huawei Gradle mirror with `networkTimeout=120000` (the standard
URL works fine on most networks/CI).

**To produce the signed APK:** run the same `npm run android:build` on any
x86_64 Linux/macOS/Windows host with JDK 17 + Android SDK 34, or use the
ready-made GitHub Actions workflow
`.github/workflows/everbloom-android-release.yml` in the parent repo
(manual dispatch; keystore supplied as the `EVERBLOOM_KEYSTORE_B64` secret).

## 3. Sekai

See `docs/SEKAI.md`. Draft is private; `sekai_publish` only with explicit approval.

## 4. Source control

GitHub/Git Gitea: this folder lives inside the CookieRunners-Everlasting-Kingdom
repo. Generated heavy/native dirs are gitignored (`node_modules`, `dist`,
`android/app/build`, assets/public). Review `git status` before committing;
never commit `.env`, `*.jks`, `signing.env`, or `sekai-session.jsonl`.
