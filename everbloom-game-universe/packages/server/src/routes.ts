import type {
  Difficulty,
  GameId,
  SessionResult,
} from '@everbloom/core';
import {
  GAME_CATALOG,
  GAME_IDS,
  ACHIEVEMENT_DEFINITIONS,
  CHARACTERS,
  ITEM_CATALOG,
  DIFFICULTIES,
  isDifficulty,
  isGameId,
  evaluateAchievements,
  maskHidden,
  levelProgress,
  rankEntries,
  listPlayableGames,
} from '@everbloom/core';
import { HttpError, type Router, type RequestContext } from './router.js';
import { Repository } from './repository.js';
import {
  isValidEmail,
  isValidHandle,
  isValidPassword,
  verifyPassword,
} from './auth.js';

/**
 * The complete REST surface of the Everbloom API.
 * All routes are registered on a single router so the server entry point
 * stays a thin wrapper.
 */

function requireAuth(ctx: RequestContext): string {
  if (!ctx.playerId) {
    throw new HttpError(401, 'unauthorized', 'A valid session token is required.');
  }
  return ctx.playerId;
}

function bodyObject(ctx: RequestContext): Record<string, unknown> {
  if (!ctx.body || typeof ctx.body !== 'object') {
    throw new HttpError(400, 'invalid_body', 'A JSON object body is required.');
  }
  return ctx.body as Record<string, unknown>;
}

/**
 * Coerce a value to a finite number.
 * `null` and `undefined` fall back to the supplied default rather than
 * coercing to 0 — `Number(null)` is 0, which would silently clamp limits.
 */
function asNumber(value: unknown, fallback = 0): number {
  if (value === null || value === undefined || value === '') return fallback;
  const parsed = typeof value === 'number' ? value : Number(value);
  return Number.isFinite(parsed) ? parsed : fallback;
}

function asString(value: unknown, fallback = ''): string {
  return typeof value === 'string' ? value : fallback;
}

export function registerRoutes(router: Router, repo: Repository): Router {
  // --------------------------------------------------------------- catalogue

  router.get(
    '/api/health',
    () => ({ status: 'ok', service: 'everbloom-api', time: new Date().toISOString() }),
    { public: true },
  );

  router.get(
    '/api/games',
    () => ({ games: GAME_CATALOG, playable: listPlayableGames() }),
    { public: true },
  );

  router.get(
    '/api/catalog',
    () => ({
      games: GAME_CATALOG,
      characters: CHARACTERS,
      achievements: ACHIEVEMENT_DEFINITIONS.map((entry) => ({
        id: entry.id,
        name: entry.name,
        description: entry.description,
        hidden: entry.hidden,
        games: entry.games,
        icon: entry.icon,
        reward: entry.reward,
      })),
      items: ITEM_CATALOG,
      difficulties: DIFFICULTIES,
    }),
    { public: true },
  );

  // ------------------------------------------------------------------- auth

  router.post(
    '/api/auth/register',
    (ctx) => {
      const body = bodyObject(ctx);
      const handle = asString(body.handle).trim();
      const email = asString(body.email).trim();
      const password = asString(body.password);
      const displayName = asString(body.displayName).trim() || handle;

      if (!isValidHandle(handle)) {
        throw new HttpError(
          400,
          'invalid_handle',
          'Handle must be 3-20 characters using letters, digits, underscore or dash.',
        );
      }
      if (!isValidEmail(email)) {
        throw new HttpError(400, 'invalid_email', 'A valid email address is required.');
      }
      if (!isValidPassword(password)) {
        throw new HttpError(400, 'invalid_password', 'Password must be at least 8 characters.');
      }
      if (repo.findAccountByHandle(handle)) {
        throw new HttpError(409, 'handle_taken', 'That handle is already registered.');
      }
      if (repo.findAccountByEmail(email)) {
        throw new HttpError(409, 'email_taken', 'That email is already registered.');
      }

      const account = repo.createAccount({ handle, email, displayName, password });
      const player = repo.createPlayerForAccount(account);
      const session = repo.createSession(account.id);

      return {
        token: session.token,
        expiresAt: session.expiresAt,
        player,
      };
    },
    { public: true },
  );

  router.post(
    '/api/auth/login',
    (ctx) => {
      const body = bodyObject(ctx);
      const identifier = asString(body.handle ?? body.email).trim();
      const password = asString(body.password);

      if (!identifier || !password) {
        throw new HttpError(400, 'missing_credentials', 'Handle/email and password are required.');
      }

      const account = repo.findAccountByHandle(identifier) ?? repo.findAccountByEmail(identifier);
      if (!account || !verifyPassword(password, account.passwordHash)) {
        throw new HttpError(401, 'invalid_credentials', 'Incorrect handle or password.');
      }

      const player = repo.findPlayerByHandle(account.handle);
      if (!player) {
        throw new HttpError(404, 'player_missing', 'Player profile not found for this account.');
      }

      const session = repo.createSession(account.id);
      return { token: session.token, expiresAt: session.expiresAt, player };
    },
    { public: true },
  );

  router.post('/api/auth/logout', (ctx) => {
    if (ctx.req.headers.authorization) {
      const token = ctx.req.headers.authorization.replace(/^Bearer\s+/i, '');
      repo.deleteSession(token);
    }
    return { ok: true };
  });

  router.get('/api/auth/me', (ctx) => {
    const playerId = requireAuth(ctx);
    const player = repo.findPlayer(playerId);
    if (!player) throw new HttpError(404, 'not_found', 'Player not found.');
    return { player };
  });

  // ---------------------------------------------------------------- players

  router.get('/api/players', () => ({ players: repo.listPlayers() }));

  router.get('/api/players/:handle', (ctx) => {
    const player = repo.findPlayerByHandle(ctx.params.handle ?? '');
    if (!player) throw new HttpError(404, 'not_found', 'Player not found.');
    return { player };
  });

  router.put('/api/players/me', (ctx) => {
    const playerId = requireAuth(ctx);
    const body = bodyObject(ctx);
    const player = repo.findPlayer(playerId);
    if (!player) throw new HttpError(404, 'not_found', 'Player not found.');

    const displayName = asString(body.displayName, player.displayName).trim();
    if (displayName.length < 1 || displayName.length > 40) {
      throw new HttpError(400, 'invalid_display_name', 'Display name must be 1-40 characters.');
    }
    const avatar = asString(body.avatar, player.avatar);
    const equipped = asString(body.equippedCharacter, player.equippedCharacter);

    if (!player.unlockedCharacters.includes(equipped)) {
      throw new HttpError(400, 'character_locked', 'That character is not unlocked yet.');
    }

    const updated = { ...player, displayName, avatar, equippedCharacter: equipped };
    repo.savePlayer(updated);
    return { player: updated };
  });

  router.patch('/api/players/me/settings', (ctx) => {
    const playerId = requireAuth(ctx);
    const body = bodyObject(ctx);
    const player = repo.findPlayer(playerId);
    if (!player) throw new HttpError(404, 'not_found', 'Player not found.');

    const settings = { ...player.settings };
    if (typeof body.masterVolume === 'number') settings.masterVolume = clamp01(body.masterVolume);
    if (typeof body.musicVolume === 'number') settings.musicVolume = clamp01(body.musicVolume);
    if (typeof body.sfxVolume === 'number') settings.sfxVolume = clamp01(body.sfxVolume);
    if (typeof body.reducedMotion === 'boolean') settings.reducedMotion = body.reducedMotion;
    if (typeof body.highContrast === 'boolean') settings.highContrast = body.highContrast;
    if (typeof body.screenShake === 'boolean') settings.screenShake = body.screenShake;
    if (typeof body.showFps === 'boolean') settings.showFps = body.showFps;
    if (typeof body.locale === 'string') settings.locale = body.locale.slice(0, 12);
    if (body.theme === 'royal' || body.theme === 'twilight' || body.theme === 'daylight') {
      settings.theme = body.theme;
    }
    if (
      body.colorBlindMode === 'off' ||
      body.colorBlindMode === 'protanopia' ||
      body.colorBlindMode === 'deuteranopia' ||
      body.colorBlindMode === 'tritanopia'
    ) {
      settings.colorBlindMode = body.colorBlindMode;
    }

    repo.updatePlayerSettings(playerId, settings);
    return { settings };
  });

  // ------------------------------------------------------------ achievements

  router.get('/api/achievements', (ctx) => {
    const playerId = ctx.playerId;
    if (!playerId) {
      return { achievements: ACHIEVEMENT_DEFINITIONS.map((entry) => ({
        id: entry.id,
        name: entry.name,
        description: entry.description,
        hidden: entry.hidden,
        games: entry.games,
        icon: entry.icon,
        reward: entry.reward,
        unlocked: false,
        progress: { current: 0, target: 1 },
      })) };
    }
    const player = repo.findPlayer(playerId);
    if (!player) throw new HttpError(404, 'not_found', 'Player not found.');
    const { achievements } = evaluateAchievements(player);
    return { achievements: maskHidden(achievements) };
  });

  // -------------------------------------------------------------- characters

  router.get('/api/characters', (ctx) => {
    const playerId = ctx.playerId;
    const player = playerId ? repo.findPlayer(playerId) : undefined;
    return {
      characters: CHARACTERS.map((character) => ({
        ...character,
        unlocked: player
          ? player.unlockedCharacters.includes(character.id) || character.unlockCost === 0
          : character.unlockCost === 0,
        owned: player?.unlockedCharacters.includes(character.id) ?? false,
      })),
    };
  });

  router.post('/api/characters/:id/unlock', (ctx) => {
    const playerId = requireAuth(ctx);
    const player = repo.findPlayer(playerId);
    if (!player) throw new HttpError(404, 'not_found', 'Player not found.');

    const character = CHARACTERS.find((entry) => entry.id === ctx.params.id);
    if (!character) throw new HttpError(404, 'not_found', 'Unknown character.');
    if (player.unlockedCharacters.includes(character.id)) {
      return { player, alreadyUnlocked: true };
    }
    if (player.level < character.unlockLevel) {
      throw new HttpError(
        403,
        'level_too_low',
        `Reach level ${character.unlockLevel} to unlock ${character.name}.`,
      );
    }
    if (player.petals < character.unlockCost) {
      throw new HttpError(
        403,
        'insufficient_petals',
        `${character.name} costs ${character.unlockCost} petals.`,
      );
    }

    const updated: typeof player = {
      ...player,
      petals: player.petals - character.unlockCost,
      unlockedCharacters: [...player.unlockedCharacters, character.id],
    };
    repo.savePlayer(updated);
    return { player: updated };
  });

  // --------------------------------------------------------------- inventory

  router.get('/api/inventory', (ctx) => {
    const playerId = requireAuth(ctx);
    return { inventory: repo.getInventory(playerId) };
  });

  router.post('/api/inventory/:id/equip', (ctx) => {
    const playerId = requireAuth(ctx);
    const inventory = repo.equipInventoryItem(playerId, ctx.params.id ?? '');
    return { inventory };
  });

  router.post('/api/inventory/:id/consume', (ctx) => {
    const playerId = requireAuth(ctx);
    const body = ctx.body && typeof ctx.body === 'object' ? (ctx.body as Record<string, unknown>) : {};
    const quantity = Math.max(1, Math.floor(asNumber(body.quantity, 1)));
    const inventory = repo.consumeInventoryItem(playerId, ctx.params.id ?? '', quantity);
    if (!inventory) {
      throw new HttpError(400, 'insufficient_items', 'You do not hold enough of that item.');
    }
    return { inventory };
  });

  // ------------------------------------------------------------- leaderboard

  router.get('/api/leaderboard/:gameId', (ctx) => {
    const gameId = ctx.params.gameId ?? '';
    if (!isGameId(gameId)) throw new HttpError(400, 'invalid_game', 'Unknown game id.');
    const rawDifficulty = ctx.query.get('difficulty') ?? 'normal';
    if (!isDifficulty(rawDifficulty)) {
      throw new HttpError(400, 'invalid_difficulty', 'Unknown difficulty.');
    }
    const limit = Math.max(1, Math.min(100, Math.floor(asNumber(ctx.query.get('limit'), 50))));
    return {
      gameId,
      difficulty: rawDifficulty,
      entries: repo.listLeaderboard(gameId, rawDifficulty, limit),
    };
  }, { public: true });

  router.get('/api/leaderboard', () => ({
    entries: rankEntries(repo.listAllLeaderboardEntries()).slice(0, 100),
  }), { public: true });

  // ------------------------------------------------------------- progression

  router.post('/api/progression/session', (ctx) => {
    const playerId = requireAuth(ctx);
    const body = bodyObject(ctx);

    const gameId = body.gameId;
    if (!isGameId(gameId)) throw new HttpError(400, 'invalid_game', 'Unknown game id.');

    const difficulty = body.difficulty ?? 'normal';
    if (!isDifficulty(difficulty)) {
      throw new HttpError(400, 'invalid_difficulty', 'Unknown difficulty.');
    }

    const result: SessionResult = {
      gameId,
      difficulty,
      score: Math.max(0, Math.floor(asNumber(body.score))),
      playtimeSeconds: Math.max(0, Math.floor(asNumber(body.playtimeSeconds))),
      won: body.won === true,
      xpEarned: Math.max(0, Math.floor(asNumber(body.xpEarned))),
      petalsEarned: Math.max(0, Math.floor(asNumber(body.petalsEarned))),
      bloomCrystalsEarned: Math.max(0, Math.floor(asNumber(body.bloomCrystalsEarned))),
      itemsDropped: Array.isArray(body.itemsDropped) ? (body.itemsDropped as SessionResult['itemsDropped']) : [],
      stats:
        body.stats && typeof body.stats === 'object'
          ? (body.stats as Record<string, number | string | boolean>)
          : {},
    };

    const outcome = repo.recordSession(playerId, result);
    return {
      player: outcome.player,
      unlockedAchievements: outcome.achievements,
      leaderboardEntry: outcome.leaderboardEntry,
      levelProgress: levelProgress(outcome.player),
    };
  });

  // -------------------------------------------------------------- save / load

  router.get('/api/saves', (ctx) => {
    const playerId = requireAuth(ctx);
    const gameId = ctx.query.get('gameId');
    if (gameId && !isGameId(gameId)) {
      throw new HttpError(400, 'invalid_game', 'Unknown game id.');
    }
    return { saves: repo.listSaves(playerId, gameId as GameId | undefined) };
  });

  router.get('/api/saves/:gameId/:slot', (ctx) => {
    const playerId = requireAuth(ctx);
    const gameId = ctx.params.gameId ?? '';
    if (!isGameId(gameId)) throw new HttpError(400, 'invalid_game', 'Unknown game id.');
    const slot = Math.max(0, Math.floor(asNumber(ctx.params.slot, 0)));
    const save = repo.getSave(playerId, gameId, slot);
    if (!save) throw new HttpError(404, 'not_found', 'No save in that slot.');
    return { save };
  });

  router.put('/api/saves/:gameId/:slot', (ctx) => {
    const playerId = requireAuth(ctx);
    const gameId = ctx.params.gameId ?? '';
    if (!isGameId(gameId)) throw new HttpError(400, 'invalid_game', 'Unknown game id.');

    const game = GAME_CATALOG.find((entry) => entry.id === gameId);
    const maxSlots = game?.saveSlots ?? 3;
    const requested = Math.max(0, Math.floor(asNumber(ctx.params.slot, 0)));
    if (requested >= maxSlots) {
      throw new HttpError(400, 'invalid_slot', `${gameId} supports ${maxSlots} save slots.`);
    }

    const body = bodyObject(ctx);
    const state =
      body.state && typeof body.state === 'object'
        ? (body.state as Record<string, unknown>)
        : {};
    const summary =
      body.summary && typeof body.summary === 'object'
        ? (body.summary as Record<string, string | number | boolean>)
        : {};

    const save = repo.writeSave({
      playerId,
      gameId,
      slot: requested,
      label: asString(body.label, `Slot ${requested + 1}`).slice(0, 60),
      state,
      summary,
      playtimeSeconds: Math.max(0, Math.floor(asNumber(body.playtimeSeconds))),
    });
    return { save };
  });

  router.delete('/api/saves/:gameId/:slot', (ctx) => {
    const playerId = requireAuth(ctx);
    const gameId = ctx.params.gameId ?? '';
    if (!isGameId(gameId)) throw new HttpError(400, 'invalid_game', 'Unknown game id.');
    const slot = Math.max(0, Math.floor(asNumber(ctx.params.slot, 0)));
    const removed = repo.deleteSave(playerId, gameId, slot);
    if (!removed) throw new HttpError(404, 'not_found', 'No save in that slot.');
    return { ok: true };
  });

  // --------------------------------------------------------- build management

  router.get('/api/builds', () => ({ builds: repo.listBuilds() }), { public: true });

  router.post('/api/builds', (ctx) => {
    const body = bodyObject(ctx);
    const gameId = body.gameId;
    if (!isGameId(gameId)) throw new HttpError(400, 'invalid_game', 'Unknown game id.');
    const target = body.target;
    if (target !== 'web' && target !== 'android' && target !== 'all') {
      throw new HttpError(400, 'invalid_target', 'Target must be web, android or all.');
    }
    const build = repo.createBuild({
      gameId,
      version: asString(body.version, '0.0.0'),
      commit: asString(body.commit),
      target,
      status: 'ready',
      artifactPath: asString(body.artifactPath),
      artifactSizeBytes: Math.max(0, Math.floor(asNumber(body.artifactSizeBytes))),
      notes: asString(body.notes),
    });
    return { build };
  }, { public: true });

  // ------------------------------------------------------- publishing status

  router.get('/api/publishing', () => ({ publishing: repo.listPublishStatus() }), { public: true });

  router.put('/api/publishing/:gameId/:target', (ctx) => {
    const gameId = ctx.params.gameId ?? '';
    if (!isGameId(gameId)) throw new HttpError(400, 'invalid_game', 'Unknown game id.');
    const target = ctx.params.target ?? '';
    if (target !== 'web' && target !== 'android' && target !== 'sekai') {
      throw new HttpError(400, 'invalid_target', 'Target must be web, android or sekai.');
    }
    const body = bodyObject(ctx);
    const state = body.state;
    if (
      state !== 'draft' &&
      state !== 'in-review' &&
      state !== 'published' &&
      state !== 'rejected' &&
      state !== 'unpublished'
    ) {
      throw new HttpError(400, 'invalid_state', 'Unknown publish state.');
    }
    const status = repo.setPublishStatus({
      gameId,
      target,
      state,
      version: asString(body.version),
      url: asString(body.url),
      notes: asString(body.notes),
      updatedAt: new Date().toISOString(),
    });
    return { publishing: status };
  }, { public: true });

  return router;
}

function clamp01(value: number): number {
  if (!Number.isFinite(value)) return 0;
  return Math.min(1, Math.max(0, value));
}

export { GAME_IDS };
export type { Difficulty };
