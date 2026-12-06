import { createRequire } from 'node:module';

/**
 * Shim for `node:sqlite`.
 *
 * Vite's SSR module runner resolves `node:`-prefixed imports against a
 * builtin list that predates `node:sqlite` (added in Node 22.5). Loading the
 * real module through `createRequire` bypasses that list entirely while
 * keeping the standard import specifier in application code.
 */
const require = createRequire(import.meta.url);

export const DatabaseSync = require('node:sqlite').DatabaseSync as unknown as typeof import('node:sqlite').DatabaseSync;
export const Backup = require('node:sqlite').Backup as unknown as typeof import('node:sqlite').Backup;
export const constants = require('node:sqlite').constants as unknown as typeof import('node:sqlite').constants;
export default { DatabaseSync, Backup, constants };
