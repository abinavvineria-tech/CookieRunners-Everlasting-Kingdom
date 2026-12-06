import { createServer, type IncomingMessage, type ServerResponse } from 'node:http';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { extname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { GAME_IDS } from '@everbloom/core';
import { openDatabase, resolveDatabasePath, type Db } from './db.js';
import { Repository } from './repository.js';
import { Router, applyCors, readJsonBody, sendError, sendJson, HttpError, type RequestContext } from './router.js';
import { registerRoutes } from './routes.js';

/**
 * The Everbloom Game Universe API server.
 *
 * Exposes `createServer()` so tests can boot an ephemeral instance on an
 * arbitrary port with an in-memory database.
 */

export interface ServerOptions {
  /** Database file path. `:memory:` creates an ephemeral database. */
  databasePath?: string;
  /** Enables WAL mode. Ignored for in-memory databases. */
  wal?: boolean;
}

export interface EverbloomServer {
  db: Db;
  repo: Repository;
  router: Router;
  /** Node HTTP server, not yet listening. */
  httpServer: ReturnType<typeof createServer>;
  listen: (port?: number, host?: string) => Promise<{ port: number; host: string }>;
  close: () => Promise<void>;
}

const STATIC_MIME: Record<string, string> = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json', '.svg': 'image/svg+xml',
  '.png': 'image/png', '.ico': 'image/x-icon', '.map': 'application/json',
};

/** Resolve the built dashboard directory (packages/dashboard/dist), overridable via EVERBLOOM_STATIC_DIR. */
export function resolveStaticDir(): string {
  if (process.env.EVERBLOOM_STATIC_DIR) return resolve(process.env.EVERBLOOM_STATIC_DIR);
  return fileURLToPath(new URL('../../dashboard/dist/', import.meta.url));
}

/** Serve the built dashboard for non-API GETs. Returns true when a response was sent. */
function tryServeStatic(req: IncomingMessage, res: ServerResponse, pathname: string): boolean {
  if (req.method !== 'GET' && req.method !== 'HEAD') return false;
  if (pathname.startsWith('/api/')) return false;
  const root = resolveStaticDir();
  const indexPath = join(root, 'index.html');
  if (!existsSync(indexPath)) return false;
  const rel = pathname === '/' ? 'index.html' : decodeURIComponent(pathname).replace(/^\/+/, '');
  let filePath = resolve(join(root, rel));
  if (!filePath.startsWith(root)) filePath = indexPath;
  if (!existsSync(filePath) || !statSync(filePath).isFile()) filePath = indexPath; // SPA fallback
  const type = STATIC_MIME[extname(filePath)] ?? 'application/octet-stream';
  const body = readFileSync(filePath);
  res.writeHead(200, { 'content-type': type, 'content-length': body.length, 'cache-control': filePath === indexPath ? 'no-cache' : 'public, max-age=86400' });
  res.end(req.method === 'HEAD' ? undefined : body);
  return true;
}

/** Extract a session token from the Authorization header. */
function bearerToken(req: IncomingMessage): string | undefined {
  const header = req.headers.authorization;
  if (typeof header !== 'string') return undefined;
  const match = /^Bearer\s+(.+)$/i.exec(header.trim());
  return match?.[1]?.trim() || undefined;
}

export function createEverbloomServer(options: ServerOptions = {}): EverbloomServer {
  const path = options.databasePath ?? resolveDatabasePath(process.env.EVERBLOOM_DB);
  const db = openDatabase({ path, wal: options.wal ?? true });
  const repo = new Repository(db);
  repo.ensurePublishRows(GAME_IDS);

  const router = new Router();
  registerRoutes(router, repo);

  const httpServer = createServer(async (req: IncomingMessage, res: ServerResponse) => {
    applyCors(res);

    if (req.method === 'OPTIONS') {
      res.writeHead(204);
      res.end();
      return;
    }

    const url = new URL(req.url ?? '/', `http://${req.headers.host ?? 'localhost'}`);

    // Built dashboard (single-command local run: API + UI from one server).
    if (tryServeStatic(req, res, url.pathname)) return;

    try {
      const { route, params } = router.match(req.method ?? 'GET', url.pathname);
      const body = await readJsonBody(req);

      const ctx: RequestContext = {
        req,
        res,
        url,
        params,
        body,
        query: url.searchParams,
      };

      // Attach identity when a valid session token is present.
      const token = bearerToken(req);
      if (token) {
        const session = repo.findSession(token);
        if (session && Date.parse(session.expiresAt) > Date.now()) {
          const account = repo.findAccountById(session.accountId);
          if (account) {
            const player = repo.findPlayerByHandle(account.handle);
            ctx.accountId = account.id;
            ctx.playerId = player?.id;
          }
        }
      }

      if (!route.public && !ctx.playerId) {
        throw new HttpError(401, 'unauthorized', 'A valid session token is required.');
      }

      const result = await route.handler(ctx);
      if (res.headersSent) return;
      sendJson(res, 200, result ?? { ok: true });
    } catch (error) {
      if (!res.headersSent) {
        sendError(res, error);
      } else {
        res.end();
      }
    }
  });

  return {
    db,
    repo,
    router,
    httpServer,
    listen: (port = 0, host = '127.0.0.1') =>
      new Promise((resolve, reject) => {
        httpServer.once('error', reject);
        httpServer.listen(port, host, () => {
          const address = httpServer.address();
          const actualPort =
            typeof address === 'object' && address !== null ? address.port : port;
          resolve({ port: actualPort, host });
        });
      }),
    close: () =>
      new Promise((resolve, reject) => {
        httpServer.close((error) => {
          db.close();
          if (error) reject(error);
          else resolve();
        });
      }),
  };
}

/** Entry point when run directly (`npm start`). */
async function main(): Promise<void> {
  const port = Number(process.env.PORT ?? 4319);
  const host = process.env.HOST ?? '0.0.0.0';
  const server = createEverbloomServer();

  const { port: actualPort } = await server.listen(port, host);
  console.log(`🌸 Everbloom API listening on http://${host}:${actualPort}`);

  const shutdown = (signal: string) => {
    console.log(`\n${signal} received — closing the Everbloom API.`);
    server
      .close()
      .then(() => process.exit(0))
      .catch(() => process.exit(1));
  };

  process.on('SIGINT', () => shutdown('SIGINT'));
  process.on('SIGTERM', () => shutdown('SIGTERM'));
}

// Only run main() when this module is the entry point.
const invokedDirectly =
  process.argv[1] !== undefined &&
  (process.argv[1].endsWith('index.js') || process.argv[1].endsWith('index.ts'));

if (invokedDirectly) {
  main().catch((error) => {
    console.error('Failed to start the Everbloom API:', error);
    process.exit(1);
  });
}
