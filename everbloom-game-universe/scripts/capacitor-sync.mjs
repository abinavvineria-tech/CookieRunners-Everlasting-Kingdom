// Build the dashboard and sync it into the Capacitor Android project.
// Fails loudly (non-zero) when prerequisites are missing — never fakes a sync.
import { existsSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';

function run(cmd, args, opts = {}) {
  const r = spawnSync(cmd, args, { stdio: 'inherit', shell: process.platform === 'win32', env: process.env, ...opts });
  if (r.status !== 0) { console.error(`FAILED: ${cmd} ${args.join(' ')} (exit ${r.status})`); process.exit(r.status ?? 1); }
}
const sdk = process.env.ANDROID_HOME || process.env.ANDROID_SDK_ROOT || join(homedir(), 'android-sdk');
if (existsSync(join(sdk, 'platforms'))) process.env.ANDROID_HOME = sdk;

if (!existsSync('android')) {
  console.log('==> No android/ project yet — running: npx cap add android');
  run('npx', ['cap', 'add', 'android']);
}
console.log('==> Building dashboard (packages/dashboard/dist)');
run('npm', ['run', 'build', '--workspace', '@everbloom/dashboard']);
console.log('==> Syncing web assets into android/');
run('npx', ['cap', 'sync', 'android']);
console.log('CAPACITOR_SYNC_OK');
