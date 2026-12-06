import type { IncomingMessage, ServerResponse } from 'node:http';

/**
 * A tiny dependency-free HTTP router.
 *
 * Routes are matched by method + exact path, or method + path prefix with
 * `:param` placeholders. Handlers receive a parsed request context.
 */

export interface RequestContext {
  req: IncomingMessage;
  res: ServerResponse;
  url: URL;
  params: Record<string, string>;
  body: unknown;
  query: URLSearchParams;
  /** Authenticated account id, when a valid session token was supplied. */
  accountId?: string;
  /** Authenticated player id, when a valid session token was supplied. */
  playerId?: string;
}

export type Handler = (ctx: RequestContext) => Promise<unknown> | unknown;

interface Route {
  method: string;
  segments: string[];
  handler: Handler;
  /** When true, the route runs even without authentication. */
  public: boolean;
}

export class HttpError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = 'HttpError';
  }
}

export class Router {
  private readonly routes: Route[] = [];

  add(method: string, path: string, handler: Handler, options: { public?: boolean } = {}): this {
    this.routes.push({
      method: method.toUpperCase(),
      segments: splitPath(path),
      handler,
      public: options.public ?? false,
    });
    return this;
  }

  get(path: string, handler: Handler, options?: { public?: boolean }): this {
    return this.add('GET', path, handler, options);
  }

  post(path: string, handler: Handler, options?: { public?: boolean }): this {
    return this.add('POST', path, handler, options);
  }

  put(path: string, handler: Handler, options?: { public?: boolean }): this {
    return this.add('PUT', path, handler, options);
  }

  patch(path: string, handler: Handler, options?: { public?: boolean }): this {
    return this.add('PATCH', path, handler, options);
  }

  delete(path: string, handler: Handler, options?: { public?: boolean }): this {
    return this.add('DELETE', path, handler, options);
  }

  /** Find a matching route, or throw 404/405. */
  match(method: string, pathname: string): { route: Route; params: Record<string, string> } {
    const requestSegments = splitPath(pathname);
    let pathMatched = false;

    for (const route of this.routes) {
      if (route.segments.length !== requestSegments.length) continue;

      const params: Record<string, string> = {};
      let matched = true;
      for (let index = 0; index < route.segments.length; index += 1) {
        const routeSegment = route.segments[index] ?? '';
        const requestSegment = requestSegments[index] ?? '';
        if (routeSegment.startsWith(':')) {
          params[routeSegment.slice(1)] = decodeURIComponent(requestSegment);
        } else if (routeSegment !== requestSegment) {
          matched = false;
          break;
        }
      }
      if (!matched) continue;

      pathMatched = true;
      if (route.method === method.toUpperCase()) {
        return { route, params };
      }
    }

    if (pathMatched) {
      throw new HttpError(405, 'method_not_allowed', `Method ${method} is not allowed for ${pathname}.`);
    }
    throw new HttpError(404, 'not_found', `No route matches ${method} ${pathname}.`);
  }
}

function splitPath(path: string): string[] {
  return path.split('/').filter((segment) => segment.length > 0);
}

/** Read and JSON-parse the request body, with a size guard. */
export async function readJsonBody(req: IncomingMessage, limitBytes = 1_000_000): Promise<unknown> {
  const chunks: Buffer[] = [];
  let size = 0;

  for await (const chunk of req) {
    const buffer = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk as string);
    size += buffer.length;
    if (size > limitBytes) {
      throw new HttpError(413, 'payload_too_large', 'Request body exceeds the 1 MB limit.');
    }
    chunks.push(buffer);
  }

  if (chunks.length === 0) return undefined;

  const raw = Buffer.concat(chunks).toString('utf8').trim();
  if (raw.length === 0) return undefined;

  try {
    return JSON.parse(raw);
  } catch {
    throw new HttpError(400, 'invalid_json', 'Request body is not valid JSON.');
  }
}

export function sendJson(res: ServerResponse, status: number, payload: unknown): void {
  const body = JSON.stringify(payload);
  res.writeHead(status, {
    'content-type': 'application/json; charset=utf-8',
    'content-length': Buffer.byteLength(body),
    'cache-control': 'no-store',
  });
  res.end(body);
}

export function sendError(res: ServerResponse, error: unknown): void {
  if (error instanceof HttpError) {
    sendJson(res, error.status, {
      error: error.code,
      message: error.message,
      status: error.status,
    });
    return;
  }
  const message = error instanceof Error ? error.message : 'Unexpected server error.';
  sendJson(res, 500, { error: 'internal_error', message, status: 500 });
}

/** CORS headers so the Vite dev server and the web build can call the API. */
export function applyCors(res: ServerResponse): void {
  res.setHeader('access-control-allow-origin', '*');
  res.setHeader('access-control-allow-headers', 'content-type, authorization');
  res.setHeader('access-control-allow-methods', 'GET,POST,PUT,PATCH,DELETE,OPTIONS');
}
