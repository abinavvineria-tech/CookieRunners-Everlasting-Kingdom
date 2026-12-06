// Build a signed release APK (or a debug APK with --debug).
// Release signing reads ONLY environment variables (never committed):
//   EVERBLOOM_KEYSTORE_PATH, EVERBLOOM_KEY_ALIAS, EVERBLOOM_KEYSTORE_PASSWORD, EVERBLOOM_KEY_PASSWORD
// The matching Gradle signing config reads the same variables (see android/app/build.gradle notes in docs).
import { existsSync, statSync } from 'node:fs';
import { homedir } from 'node:os';
import { join, resolve } from 'node:path';
import { spawnSync } from 'node:child_process';

const debug = process.argv.includes('--debug');
function run(cmd, args, opts = {}) {
  const r = spawnSync(cmd, args, { stdio: 'inherit', shell: process.platform === 'win32', env: process.env, ...opts });
  if (r.status !== 0) { console.error(`FAILED: ${cmd} ${args.join(' ')} (exit ${r.status})`); process.exit(r.status ?? 1); }
}
const sdk = process.env.ANDROID_HOME || process.env.ANDROID_SDK_ROOT || join(homedir(), 'android-sdk');
if (!existsSync(join(sdk, 'platforms', 'android-34'))) {
  console.error(`Android platform android-34 not found under ${sdk}. Run: bash scripts/setup-android-sdk.sh`);
  process.exit(2);
}
process.env.ANDROID_HOME = sdk;
const javaCheck = spawnSync('java', ['-version'], { encoding: 'utf8' });
if (javaCheck.status !== 0) { console.error('Java not found on PATH. Install a JDK (17+) first.'); process.exit(2); }

if (!debug) {
  const missing = ['EVERBLOOM_KEYSTORE_PATH', 'EVERBLOOM_KEY_ALIAS', 'EVERBLOOM_KEYSTORE_PASSWORD', 'EVERBLOOM_KEY_PASSWORD']
    .filter((k) => !process.env[k]);
  if (missing.length) {
    console.error(`Missing signing env vars: ${missing.join(', ')}.`);
    console.error('See .env.example / docs/PUBLISHING.md to generate a keystore outside the repo. Refusing to fake a signed release.');
    process.exit(2);
  }
  if (!existsSync(process.env.EVERBLOOM_KEYSTORE_PATH)) {
    console.error(`Keystore not found at EVERBLOOM_KEYSTORE_PATH. Refusing to fake a signed release.`);
    process.exit(2);
  }
}

run('node', ['scripts/capacitor-sync.mjs']);
const task = debug ? 'assembleDebug' : 'assembleRelease';
run('./gradlew', [task], { cwd: 'android' });
const apk = resolve(`android/app/build/outputs/apk/${debug ? 'debug' : 'release'}/app-${debug ? 'debug' : 'release'}.apk`);
if (!existsSync(apk)) { console.error(`APK not produced at ${apk}`); process.exit(1); }
console.log(`APK_READY=${apk} SIZE_BYTES=${statSync(apk).size}`);

// Verify the signature when apksigner is available.
const apksigner = join(sdk, 'build-tools', '34.0.0', 'apksigner');
if (existsSync(apksigner)) run(apksigner, ['verify', '--verbose', '--print-certs', apk]);
else console.log('apksigner not found — skipping signature verification step.');
