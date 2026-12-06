import { defineConfig } from 'vitest/config';
import { fileURLToPath } from 'node:url';

/**
 * Vitest configuration.
 *
 * `node:sqlite` is shimmed because Vite's SSR module runner resolves
 * `node:`-prefixed specifiers against a builtin list that predates the
 * module's addition in Node 22.5.
 */
export default defineConfig({
  resolve: {
    alias: {
      'node:sqlite': fileURLToPath(
        new URL('./packages/server/test/node-sqlite-shim.ts', import.meta.url),
      ),
    },
  },
  test: {
    include: ['packages/*/test/**/*.test.ts', 'packages/games/*/test/**/*.test.ts', 'packages/*/src/**/*.test.ts'],
    environment: 'node',
    globals: false,
    testTimeout: 20_000,
    hookTimeout: 20_000,
    reporters: 'verbose',
    server: {
      deps: {
        inline: [/@everbloom/],
      },
    },
  },
});
