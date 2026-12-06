import type {
  Achievement,
  BuildRecord,
  Character,
  GameDescriptor,
  GameId,
  InventoryItem,
  LeaderboardEntry,
  PlayerProfile,
  PlayerSettings,
  PublishStatus,
  SaveSlot,
  SessionResult,
  Difficulty,
} from '@everbloom/core';

/**
 * Typed client for the Everbloom API.
 *
 * The token is held in memory plus localStorage so a page reload keeps the
 * session. No credential material other than the opaque session token is
 * ever persisted.
 */

const TOKEN_KEY = 'everbloom.session.token';
const BASE_URL = (import.meta.env?.VITE_API_BASE_URL as string | undefined) ?? '';

export class ApiClientError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = 'ApiClientError';
  }
}

let sessionToken: string | null = readStoredToken();

function readStoredToken(): string | null {
  try {
    return globalThis.localStorage?.getItem(TOKEN_KEY) ?? null;
  } catch {
    return null;
  }
}

export function getToken(): string | null {
  return sessionToken;
}

export function setToken(token: string | null): void {
  sessionToken = token;
  try {
    if (token) globalThis.localStorage?.setItem(TOKEN_KEY, token);
    else globalThis.localStorage?.removeItem(TOKEN_KEY);
  } catch {
    // Storage may be unavailable (private mode); the in-memory token still works.
  }
}

async function request<T>(
  path: string,
  options: { method?: string; body?: unknown; auth?: boolean } = {},
): Promise<T> {
  const headers: Record<string, string> = { 'content-type': 'application/json' };
  if (options.auth !== false && sessionToken) {
    headers.authorization = `Bearer ${sessionToken}`;
  }

  const response = await fetch(`${BASE_URL}${path}`, {
    method: options.method ?? 'GET',
    headers,
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });

  const text = await response.text();
  let payload: unknown = undefined;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = text;
    }
  }

  if (!response.ok) {
    const error = (payload ?? {}) as { error?: string; message?: string };
    throw new ApiClientError(
      response.status,
      error.error ?? 'request_failed',
      error.message ?? `Request to ${path} failed with status ${response.status}.`,
    );
  }

  return payload as T;
}

export const api = {
  // --------------------------------------------------------------- catalogue
  games: () => request<{ games: GameDescriptor[] }>('/api/games', { auth: false }),
  catalog: () =>
    request<{
      games: GameDescriptor[];
      characters: Character[];
      achievements: Achievement[];
      items: InventoryItem[];
      difficulties: Difficulty[];
    }>('/api/catalog', { auth: false }),

  // -------------------------------------------------------------------- auth
  register: (input: { handle: string; email: string; password: string; displayName?: string }) =>
    request<{ token: string; expiresAt: string; player: PlayerProfile }>('/api/auth/register', {
      method: 'POST',
      body: input,
      auth: false,
    }),
  login: (input: { handle: string; password: string }) =>
    request<{ token: string; expiresAt: string; player: PlayerProfile }>('/api/auth/login', {
      method: 'POST',
      body: input,
      auth: false,
    }),
  logout: () => request<{ ok: boolean }>('/api/auth/logout', { method: 'POST' }),
  me: () => request<{ player: PlayerProfile }>('/api/auth/me'),

  // ----------------------------------------------------------------- players
  players: () => request<{ players: PlayerProfile[] }>('/api/players', { auth: false }),
  player: (handle: string) =>
    request<{ player: PlayerProfile }>(`/api/players/${encodeURIComponent(handle)}`, { auth: false }),
  updateProfile: (input: { displayName?: string; avatar?: string; equippedCharacter?: string }) =>
    request<{ player: PlayerProfile }>('/api/players/me', { method: 'PUT', body: input }),
  updateSettings: (input: Partial<PlayerSettings>) =>
    request<{ settings: PlayerSettings }>('/api/players/me/settings', {
      method: 'PATCH',
      body: input,
    }),

  // ------------------------------------------------------------ achievements
  achievements: () => request<{ achievements: Achievement[] }>('/api/achievements', { auth: false }),

  // -------------------------------------------------------------- characters
  characters: () =>
    request<{ characters: (Character & { unlocked: boolean; owned: boolean })[] }>('/api/characters', {
      auth: false,
    }),
  unlockCharacter: (id: string) =>
    request<{ player: PlayerProfile }>(`/api/characters/${encodeURIComponent(id)}/unlock`, {
      method: 'POST',
    }),

  // --------------------------------------------------------------- inventory
  inventory: () => request<{ inventory: InventoryItem[] }>('/api/inventory'),
  equipItem: (id: string) =>
    request<{ inventory: InventoryItem[] }>(`/api/inventory/${encodeURIComponent(id)}/equip`, {
      method: 'POST',
    }),
  consumeItem: (id: string, quantity = 1) =>
    request<{ inventory: InventoryItem[] }>(`/api/inventory/${encodeURIComponent(id)}/consume`, {
      method: 'POST',
      body: { quantity },
    }),

  // ------------------------------------------------------------- leaderboard
  leaderboard: (gameId: GameId, difficulty: Difficulty = 'normal', limit = 50) =>
    request<{ entries: LeaderboardEntry[] }>(
      `/api/leaderboard/${gameId}?difficulty=${difficulty}&limit=${limit}`,
      { auth: false },
    ),

  // -------------------------------------------------------------- progression
  recordSession: (result: SessionResult) =>
    request<{
      player: PlayerProfile;
      unlockedAchievements: string[];
      leaderboardEntry?: LeaderboardEntry;
      levelProgress: number;
    }>('/api/progression/session', { method: 'POST', body: result }),

  // ------------------------------------------------------------- save / load
  saves: (gameId?: GameId) =>
    request<{ saves: SaveSlot[] }>(gameId ? `/api/saves?gameId=${gameId}` : '/api/saves'),
  save: (gameId: GameId, slot: number, input: {
    label: string;
    state: Record<string, unknown>;
    summary: Record<string, string | number | boolean>;
    playtimeSeconds: number;
  }) => request<{ save: SaveSlot }>(`/api/saves/${gameId}/${slot}`, { method: 'PUT', body: input }),
  loadSave: (gameId: GameId, slot: number) =>
    request<{ save: SaveSlot }>(`/api/saves/${gameId}/${slot}`),
  deleteSave: (gameId: GameId, slot: number) =>
    request<{ ok: boolean }>(`/api/saves/${gameId}/${slot}`, { method: 'DELETE' }),

  // ----------------------------------------------------- builds & publishing
  builds: () => request<{ builds: BuildRecord[] }>('/api/builds', { auth: false }),
  createBuild: (input: Partial<BuildRecord> & { gameId: GameId }) =>
    request<{ build: BuildRecord }>('/api/builds', { method: 'POST', body: input }),
  publishing: () => request<{ publishing: PublishStatus[] }>('/api/publishing', { auth: false }),
  setPublishing: (gameId: GameId, target: PublishStatus['target'], input: Partial<PublishStatus>) =>
    request<{ publishing: PublishStatus }>(`/api/publishing/${gameId}/${target}`, {
      method: 'PUT',
      body: input,
    }),
};
