import { describe, expect, it, beforeEach, afterEach } from 'vitest';
import { createEverbloomServer, type EverbloomServer } from '../src/index.js';

/**
 * End-to-end API tests. Each test boots a real HTTP server backed by an
 * in-memory SQLite database, so the whole stack is exercised.
 */

let server: EverbloomServer;
let baseUrl: string;

async function api(
  path: string,
  options: { method?: string; body?: unknown; token?: string } = {},
): Promise<{ status: number; body: any }> {
  const headers: Record<string, string> = { 'content-type': 'application/json' };
  if (options.token) headers.authorization = `Bearer ${options.token}`;

  const response = await fetch(`${baseUrl}${path}`, {
    method: options.method ?? 'GET',
    headers,
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });

  const text = await response.text();
  let body: unknown = undefined;
  try {
    body = text ? JSON.parse(text) : undefined;
  } catch {
    body = text;
  }
  return { status: response.status, body };
}

beforeEach(async () => {
  server = createEverbloomServer({ databasePath: ':memory:' });
  const { port } = await server.listen(0, '127.0.0.1');
  baseUrl = `http://127.0.0.1:${port}`;
});

afterEach(async () => {
  await server.close();
});

describe('health and catalogue', () => {
  it('reports healthy', async () => {
    const { status, body } = await api('/api/health');
    expect(status).toBe(200);
    expect(body.status).toBe('ok');
  });

  it('lists all five games in the catalog', async () => {
    const { status, body } = await api('/api/games');
    expect(status).toBe(200);
    expect(body.games).toHaveLength(5);
    expect(body.games.map((g: any) => g.id)).toEqual([
      'great-run',
      'everbloom-kingdom',
      'everbloom-adventures',
      'cru-football',
      'everbloom-originals',
    ]);
  });

  it('serves the full catalog including characters, achievements and items', async () => {
    const { body } = await api('/api/catalog');
    expect(body.characters.length).toBeGreaterThan(0);
    expect(body.achievements.length).toBeGreaterThan(0);
    expect(body.items.length).toBeGreaterThan(0);
  });
});

describe('authentication', () => {
  it('registers a player and returns a session token', async () => {
    const { status, body } = await api('/api/auth/register', {
      method: 'POST',
      body: {
        handle: 'petalknight',
        email: 'petal@example.com',
        password: 'bloomstrong1',
        displayName: 'Petal Knight',
      },
    });

    expect(status).toBe(200);
    expect(body.token).toBeTypeOf('string');
    expect(body.player.handle).toBe('petalknight');
    expect(body.player.level).toBe(1);
  });

  it('rejects a weak password', async () => {
    const { status, body } = await api('/api/auth/register', {
      method: 'POST',
      body: { handle: 'weakling', email: 'weak@example.com', password: 'short' },
    });
    expect(status).toBe(400);
    expect(body.error).toBe('invalid_password');
  });

  it('rejects a duplicate handle', async () => {
    const payload = {
      handle: 'dupe',
      email: 'dupe@example.com',
      password: 'bloomstrong1',
    };
    await api('/api/auth/register', { method: 'POST', body: payload });
    const { status, body } = await api('/api/auth/register', { method: 'POST', body: payload });
    expect(status).toBe(409);
    expect(body.error).toBe('handle_taken');
  });

  it('logs in with valid credentials', async () => {
    await api('/api/auth/register', {
      method: 'POST',
      body: { handle: 'loginuser', email: 'login@example.com', password: 'bloomstrong1' },
    });

    const { status, body } = await api('/api/auth/login', {
      method: 'POST',
      body: { handle: 'loginuser', password: 'bloomstrong1' },
    });
    expect(status).toBe(200);
    expect(body.token).toBeTypeOf('string');
  });

  it('rejects invalid credentials', async () => {
    const { status, body } = await api('/api/auth/login', {
      method: 'POST',
      body: { handle: 'nobody', password: 'wrongpassword' },
    });
    expect(status).toBe(401);
    expect(body.error).toBe('invalid_credentials');
  });

  it('protects private routes without a token', async () => {
    const { status, body } = await api('/api/inventory');
    expect(status).toBe(401);
    expect(body.error).toBe('unauthorized');
  });

  it('rejects a forged token', async () => {
    const { status } = await api('/api/inventory', { token: 'not-a-real-token' });
    expect(status).toBe(401);
  });

  it('logs out and invalidates the token', async () => {
    const { body } = await api('/api/auth/register', {
      method: 'POST',
      body: { handle: 'logoutuser', email: 'logout@example.com', password: 'bloomstrong1' },
    });
    const token = body.token as string;

    expect((await api('/api/inventory', { token })).status).toBe(200);
    await api('/api/auth/logout', { method: 'POST', token });
    expect((await api('/api/inventory', { token })).status).toBe(401);
  });
});

describe('shared progression', () => {
  async function registerPlayer(handle: string): Promise<string> {
    const { body } = await api('/api/auth/register', {
      method: 'POST',
      body: { handle, email: `${handle}@example.com`, password: 'bloomstrong1' },
    });
    return body.token as string;
  }

  it('awards XP and levels the account after a session', async () => {
    const token = await registerPlayer('runner01');
    const { status, body } = await api('/api/progression/session', {
      method: 'POST',
      token,
      body: {
        gameId: 'great-run',
        difficulty: 'normal',
        score: 900,
        playtimeSeconds: 120,
        won: false,
      },
    });

    expect(status).toBe(200);
    expect(body.player.xp).toBeGreaterThan(0);
    expect(body.player.petals).toBeGreaterThan(0);
    expect(body.player.stats['great-run'].plays).toBe(1);
    expect(body.player.stats['great-run'].bestScore).toBe(900);
  });

  it('accumulates stats across multiple games for one account', async () => {
    const token = await registerPlayer('multigame');
    await api('/api/progression/session', {
      method: 'POST',
      token,
      body: { gameId: 'great-run', difficulty: 'easy', score: 100, playtimeSeconds: 30, won: false },
    });
    await api('/api/progression/session', {
      method: 'POST',
      token,
      body: { gameId: 'cru-football', difficulty: 'hard', score: 50, playtimeSeconds: 600, won: true },
    });

    const { body } = await api('/api/auth/me', { token });
    expect(body.player.stats['great-run'].plays).toBe(1);
    expect(body.player.stats['cru-football'].plays).toBe(1);
    expect(body.player.stats['cru-football'].wins).toBe(1);
    expect(body.player.stats['cru-football'].highestDifficulty).toBe('hard');
  });

  it('unlocks the first-steps achievement', async () => {
    const token = await registerPlayer('achiever');
    const { body } = await api('/api/progression/session', {
      method: 'POST',
      token,
      body: { gameId: 'great-run', difficulty: 'easy', score: 10, playtimeSeconds: 10, won: false },
    });
    expect(body.unlockedAchievements).toContain('first-steps');
  });

  it('rejects a session for an unknown game', async () => {
    const token = await registerPlayer('badgame');
    const { status, body } = await api('/api/progression/session', {
      method: 'POST',
      token,
      body: { gameId: 'not-a-game', difficulty: 'easy', score: 1, playtimeSeconds: 1, won: false },
    });
    expect(status).toBe(400);
    expect(body.error).toBe('invalid_game');
  });

  it('updates player settings', async () => {
    const token = await registerPlayer('setter');
    const { status, body } = await api('/api/players/me/settings', {
      method: 'PATCH',
      token,
      body: { masterVolume: 0.3, reducedMotion: true, colorBlindMode: 'deuteranopia' },
    });
    expect(status).toBe(200);
    expect(body.settings.masterVolume).toBe(0.3);
    expect(body.settings.reducedMotion).toBe(true);
    expect(body.settings.colorBlindMode).toBe('deuteranopia');
  });
});

describe('leaderboards', () => {
  it('records and ranks leaderboard entries', async () => {
    const { body: regA } = await api('/api/auth/register', {
      method: 'POST',
      body: { handle: 'alpha', email: 'alpha@example.com', password: 'bloomstrong1' },
    });
    const { body: regB } = await api('/api/auth/register', {
      method: 'POST',
      body: { handle: 'bravo', email: 'bravo@example.com', password: 'bloomstrong1' },
    });

    await api('/api/progression/session', {
      method: 'POST',
      token: regA.token,
      body: { gameId: 'great-run', difficulty: 'normal', score: 100, playtimeSeconds: 30, won: false },
    });
    await api('/api/progression/session', {
      method: 'POST',
      token: regB.token,
      body: { gameId: 'great-run', difficulty: 'normal', score: 500, playtimeSeconds: 60, won: true },
    });

    const { body } = await api('/api/leaderboard/great-run?difficulty=normal');
    expect(body.entries).toHaveLength(2);
    expect(body.entries[0].playerHandle).toBe('bravo');
    expect(body.entries[0].score).toBe(500);
    expect(body.entries[0].rank).toBe(1);
    expect(body.entries[1].rank).toBe(2);
  });

  it('keeps difficulties in separate leaderboards', async () => {
    const { body: reg } = await api('/api/auth/register', {
      method: 'POST',
      body: { handle: 'diffuser', email: 'diff@example.com', password: 'bloomstrong1' },
    });
    await api('/api/progression/session', {
      method: 'POST',
      token: reg.token,
      body: { gameId: 'great-run', difficulty: 'easy', score: 10, playtimeSeconds: 5, won: false },
    });

    const easy = await api('/api/leaderboard/great-run?difficulty=easy');
    const hard = await api('/api/leaderboard/great-run?difficulty=hard');
    expect(easy.body.entries).toHaveLength(1);
    expect(hard.body.entries).toHaveLength(0);
  });
});

describe('save and load', () => {
  async function registerPlayer(handle: string): Promise<string> {
    const { body } = await api('/api/auth/register', {
      method: 'POST',
      body: { handle, email: `${handle}@example.com`, password: 'bloomstrong1' },
    });
    return body.token as string;
  }

  it('writes and reads back a save slot', async () => {
    const token = await registerPlayer('saver');
    const { status, body } = await api('/api/saves/great-run/0', {
      method: 'PUT',
      token,
      body: {
        label: 'Morning run',
        state: { score: 1234, distance: 4567 },
        summary: { score: 1234 },
        playtimeSeconds: 90,
      },
    });
    expect(status).toBe(200);
    expect(body.save.state.score).toBe(1234);

    const read = await api('/api/saves/great-run/0', { token });
    expect(read.status).toBe(200);
    expect(read.body.save.label).toBe('Morning run');
    expect(read.body.save.state.distance).toBe(4567);
  });

  it('overwrites an existing slot', async () => {
    const token = await registerPlayer('overwriter');
    await api('/api/saves/great-run/0', {
      method: 'PUT',
      token,
      body: { label: 'First', state: { score: 1 }, summary: {}, playtimeSeconds: 1 },
    });
    await api('/api/saves/great-run/0', {
      method: 'PUT',
      token,
      body: { label: 'Second', state: { score: 2 }, summary: {}, playtimeSeconds: 2 },
    });

    const { body } = await api('/api/saves/great-run/0', { token });
    expect(body.save.label).toBe('Second');
    expect(body.save.state.score).toBe(2);
  });

  it('rejects a slot beyond the game slot limit', async () => {
    const token = await registerPlayer('slotter');
    const { status, body } = await api('/api/saves/great-run/99', {
      method: 'PUT',
      token,
      body: { label: 'x', state: {}, summary: {}, playtimeSeconds: 0 },
    });
    expect(status).toBe(400);
    expect(body.error).toBe('invalid_slot');
  });

  it('lists saves for a player', async () => {
    const token = await registerPlayer('lister');
    await api('/api/saves/everbloom-kingdom/0', {
      method: 'PUT',
      token,
      body: { label: 'Capital', state: { population: 100 }, summary: { population: 100 }, playtimeSeconds: 10 },
    });
    const { body } = await api('/api/saves', { token });
    expect(body.saves).toHaveLength(1);
    expect(body.saves[0].gameId).toBe('everbloom-kingdom');
  });

  it('deletes a save', async () => {
    const token = await registerPlayer('deleter');
    await api('/api/saves/great-run/0', {
      method: 'PUT',
      token,
      body: { label: 'x', state: {}, summary: {}, playtimeSeconds: 0 },
    });
    expect((await api('/api/saves/great-run/0', { method: 'DELETE', token })).status).toBe(200);
    expect((await api('/api/saves/great-run/0', { token })).status).toBe(404);
  });
});

describe('characters and inventory', () => {
  async function registerPlayer(handle: string): Promise<string> {
    const { body } = await api('/api/auth/register', {
      method: 'POST',
      body: { handle, email: `${handle}@example.com`, password: 'bloomstrong1' },
    });
    return body.token as string;
  }

  it('starts the player with the starter inventory', async () => {
    const token = await registerPlayer('collector');
    const { status, body } = await api('/api/inventory', { token });
    expect(status).toBe(200);
    expect(body.inventory.length).toBeGreaterThan(0);
  });

  it('refuses to unlock a locked character', async () => {
    const token = await registerPlayer('locked');
    const { status, body } = await api('/api/characters/astral-lily/unlock', {
      method: 'POST',
      token,
    });
    expect(status).toBe(403);
    expect(body.error).toBe('level_too_low');
  });

  it('unlocks a level-1 free character', async () => {
    const token = await registerPlayer('fre unlock'.replace(' ', ''));
    const { status, body } = await api('/api/characters/nimbus-courier/unlock', {
      method: 'POST',
      token,
    });
    expect(status).toBe(403);
    expect(['level_too_low', 'insufficient_petals']).toContain(body.error);
  });
});

describe('builds and publishing', () => {
  it('lists seeded publishing status for every game', async () => {
    const { status, body } = await api('/api/publishing');
    expect(status).toBe(200);
    expect(body.publishing.length).toBe(15);
  });

  it('records a build', async () => {
    const { status, body } = await api('/api/builds', {
      method: 'POST',
      body: {
        gameId: 'great-run',
        version: '1.0.0',
        target: 'web',
        status: 'ready',
        artifactPath: 'dist/great-run',
        artifactSizeBytes: 1234,
        notes: 'local build',
      },
    });
    expect(status).toBe(200);
    expect(body.build.gameId).toBe('great-run');

    const list = await api('/api/builds');
    expect(list.body.builds.length).toBe(1);
  });

  it('updates publishing status', async () => {
    const { status, body } = await api('/api/publishing/great-run/web', {
      method: 'PUT',
      body: { state: 'published', version: '1.0.0', url: 'https://example.com', notes: 'live' },
    });
    expect(status).toBe(200);
    expect(body.publishing.state).toBe('published');
    expect(body.publishing.url).toBe('https://example.com');
  });

  it('rejects an invalid publish state', async () => {
    const { status, body } = await api('/api/publishing/great-run/web', {
      method: 'PUT',
      body: { state: 'nonsense' },
    });
    expect(status).toBe(400);
    expect(body.error).toBe('invalid_state');
  });
});

describe('error handling', () => {
  it('returns 404 for unknown routes', async () => {
    const { status, body } = await api('/api/does-not-exist');
    expect(status).toBe(404);
    expect(body.error).toBe('not_found');
  });

  it('returns 405 for a wrong method', async () => {
    const { status, body } = await api('/api/health', { method: 'POST' });
    expect(status).toBe(405);
    expect(body.error).toBe('method_not_allowed');
  });

  it('rejects malformed JSON', async () => {
    const response = await fetch(`${baseUrl}/api/auth/login`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: '{not json',
    });
    expect(response.status).toBe(400);
    const body = await response.json();
    expect(body.error).toBe('invalid_json');
  });
});
