import type {
  Account,
  BuildRecord,
  Difficulty,
  GameId,
  GameStats,
  InventoryItem,
  LeaderboardEntry,
  PlayerProfile,
  PlayerSettings,
  PublishStatus,
  SaveSlot,
  SessionResult,
} from '@everbloom/core';
import {
  applySession,
  createPlayer,
  defaultInventory,
  defaultSettings,
  emptyStats,
  evaluateAchievements,
  titleForLevel,
  addItems,
  equipItem,
  removeItems,
  normalizeSlot,
  parseSaveEnvelope,
} from '@everbloom/core';
import { newId, transaction, type Db } from './db.js';
import { hashPassword, generateSessionToken, sessionExpiry } from './auth.js';

/**
 * Repository layer: every SQL statement in the server lives here.
 * The API routes never touch the database directly.
 */

function parseJson<T>(raw: string, fallback: T): T {
  try {
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

export class Repository {
  constructor(private readonly db: Db) {}

  // ---------------------------------------------------------------- accounts

  createAccount(input: {
    handle: string;
    email: string;
    displayName: string;
    password: string;
  }): Account {
    const now = new Date().toISOString();
    const account: Account = {
      id: newId('acc'),
      handle: input.handle,
      email: input.email.toLowerCase(),
      displayName: input.displayName,
      passwordHash: hashPassword(input.password),
      createdAt: now,
    };
    this.db
      .prepare(
        `INSERT INTO accounts (id, handle, email, display_name, password_hash, created_at)
         VALUES (?, ?, ?, ?, ?, ?)`,
      )
      .run(
        account.id,
        account.handle,
        account.email,
        account.displayName,
        account.passwordHash,
        account.createdAt,
      );
    return account;
  }

  findAccountByHandle(handle: string): Account | undefined {
    const row = this.db
      .prepare('SELECT * FROM accounts WHERE handle = ?')
      .get(handle) as Record<string, unknown> | undefined;
    return row ? mapAccount(row) : undefined;
  }

  findAccountByEmail(email: string): Account | undefined {
    const row = this.db
      .prepare('SELECT * FROM accounts WHERE email = ?')
      .get(email.toLowerCase()) as Record<string, unknown> | undefined;
    return row ? mapAccount(row) : undefined;
  }

  findAccountById(id: string): Account | undefined {
    const row = this.db
      .prepare('SELECT * FROM accounts WHERE id = ?')
      .get(id) as Record<string, unknown> | undefined;
    return row ? mapAccount(row) : undefined;
  }

  // ---------------------------------------------------------------- sessions

  createSession(accountId: string): { token: string; expiresAt: string } {
    const token = generateSessionToken();
    const expiresAt = sessionExpiry();
    const now = new Date().toISOString();
    this.db
      .prepare('INSERT INTO sessions (token, account_id, created_at, expires_at) VALUES (?, ?, ?, ?)')
      .run(token, accountId, now, expiresAt);
    return { token, expiresAt };
  }

  findSession(token: string): { accountId: string; expiresAt: string } | undefined {
    const row = this.db
      .prepare('SELECT account_id, expires_at FROM sessions WHERE token = ?')
      .get(token) as Record<string, unknown> | undefined;
    if (!row) return undefined;
    return { accountId: String(row.account_id), expiresAt: String(row.expires_at) };
  }

  deleteSession(token: string): void {
    this.db.prepare('DELETE FROM sessions WHERE token = ?').run(token);
  }

  pruneExpiredSessions(now = new Date().toISOString()): number {
    const result = this.db.prepare('DELETE FROM sessions WHERE expires_at < ?').run(now);
    return Number(result.changes ?? 0);
  }

  // ----------------------------------------------------------------- players

  createPlayerForAccount(account: Account): PlayerProfile {
    const player = createPlayer({
      id: newId('ply'),
      handle: account.handle,
      displayName: account.displayName,
    });

    this.db
      .prepare(
        `INSERT INTO players (
           id, account_id, handle, display_name, avatar, title, level, xp,
           xp_into_level, xp_to_next_level, petals, bloom_crystals,
           equipped_character, unlocked_characters, unlocked_achievements,
           settings, stats, created_at, last_seen_at
         ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      )
      .run(
        player.id,
        account.id,
        player.handle,
        player.displayName,
        player.avatar,
        player.title,
        player.level,
        player.xp,
        player.xpIntoLevel,
        player.xpToNextLevel,
        player.petals,
        player.bloomCrystals,
        player.equippedCharacter,
        JSON.stringify(player.unlockedCharacters),
        JSON.stringify(player.unlockedAchievements),
        JSON.stringify(player.settings),
        JSON.stringify(player.stats),
        player.createdAt,
        player.lastSeenAt,
      );

    this.replaceInventory(player.id, defaultInventory());
    return player;
  }

  findPlayer(playerId: string): PlayerProfile | undefined {
    const row = this.db
      .prepare('SELECT * FROM players WHERE id = ?')
      .get(playerId) as Record<string, unknown> | undefined;
    return row ? mapPlayer(row) : undefined;
  }

  findPlayerByHandle(handle: string): PlayerProfile | undefined {
    const row = this.db
      .prepare('SELECT * FROM players WHERE handle = ?')
      .get(handle) as Record<string, unknown> | undefined;
    return row ? mapPlayer(row) : undefined;
  }

  listPlayers(limit = 100): PlayerProfile[] {
    const rows = this.db
      .prepare('SELECT * FROM players ORDER BY level DESC, xp DESC LIMIT ?')
      .all(Math.max(1, Math.min(500, limit))) as Record<string, unknown>[];
    return rows.map(mapPlayer);
  }

  savePlayer(player: PlayerProfile): void {
    this.db
      .prepare(
        `UPDATE players SET
           display_name = ?, avatar = ?, title = ?, level = ?, xp = ?,
           xp_into_level = ?, xp_to_next_level = ?, petals = ?, bloom_crystals = ?,
           equipped_character = ?, unlocked_characters = ?, unlocked_achievements = ?,
           settings = ?, stats = ?, last_seen_at = ?
         WHERE id = ?`,
      )
      .run(
        player.displayName,
        player.avatar,
        player.title,
        player.level,
        player.xp,
        player.xpIntoLevel,
        player.xpToNextLevel,
        player.petals,
        player.bloomCrystals,
        player.equippedCharacter,
        JSON.stringify(player.unlockedCharacters),
        JSON.stringify(player.unlockedAchievements),
        JSON.stringify(player.settings),
        JSON.stringify(player.stats),
        player.lastSeenAt,
        player.id,
      );
    this.replaceInventory(player.id, this.getInventory(player.id));
  }

  updatePlayerSettings(playerId: string, settings: PlayerSettings): void {
    this.db
      .prepare('UPDATE players SET settings = ? WHERE id = ?')
      .run(JSON.stringify(settings), playerId);
  }

  // -------------------------------------------------------------- inventory

  getInventory(playerId: string): InventoryItem[] {
    const rows = this.db
      .prepare('SELECT * FROM inventory WHERE player_id = ?')
      .all(playerId) as Record<string, unknown>[];
    if (rows.length === 0) return defaultInventory();
    return rows.map((row) => ({
      id: String(row.item_id),
      name: String(row.item_id),
      description: '',
      rarity: 'common' as const,
      quantity: Number(row.quantity ?? 0),
      usableIn: [],
      icon: '🌸',
      equippable: false,
      equipped: Boolean(row.equipped),
    }));
  }

  replaceInventory(playerId: string, items: readonly InventoryItem[]): void {
    transaction(this.db, () => {
      this.db.prepare('DELETE FROM inventory WHERE player_id = ?').run(playerId);
      const insert = this.db.prepare(
        'INSERT INTO inventory (player_id, item_id, quantity, equipped) VALUES (?, ?, ?, ?)',
      );
      for (const item of items) {
        insert.run(playerId, item.id, item.quantity, item.equipped ? 1 : 0);
      }
    });
  }

  addInventoryItems(playerId: string, additions: readonly InventoryItem[]): InventoryItem[] {
    const next = addItems(this.getInventory(playerId), additions);
    this.replaceInventory(playerId, next);
    return next;
  }

  consumeInventoryItem(playerId: string, itemId: string, quantity = 1): InventoryItem[] | null {
    const next = removeItems(this.getInventory(playerId), [
      { ...emptyItem(itemId), quantity },
    ]);
    if (!next) return null;
    this.replaceInventory(playerId, next);
    return next;
  }

  equipInventoryItem(playerId: string, itemId: string): InventoryItem[] {
    const next = equipItem(this.getInventory(playerId), itemId);
    this.replaceInventory(playerId, next);
    return next;
  }

  // ------------------------------------------------------------- progression

  /**
   * Apply a finished session: progression, stats, achievements and leaderboard.
   */
  recordSession(
    playerId: string,
    result: SessionResult,
  ): { player: PlayerProfile; achievements: string[]; leaderboardEntry?: LeaderboardEntry } {
    return transaction(this.db, () => {
      const current = this.findPlayer(playerId);
      if (!current) throw new Error('Player not found.');

      const outcome = applySession(current, result);
      const player: PlayerProfile = {
        ...outcome.player,
        title: titleForLevel(outcome.player.level),
      };

      // Achievements are evaluated against the post-session profile.
      const { achievements, newlyUnlocked } = evaluateAchievements(player);
      const unlockedIds = [...player.unlockedAchievements];
      const rewardItems: InventoryItem[] = [];
      let rewardPetals = 0;
      let rewardCrystals = 0;

      for (const achievement of newlyUnlocked) {
        unlockedIds.push(achievement.id);
        rewardPetals += achievement.reward.petals;
        rewardCrystals += achievement.reward.bloomCrystals;
        rewardItems.push(...achievement.reward.items);
      }

      player.unlockedAchievements = unlockedIds;
      player.petals += rewardPetals;
      player.bloomCrystals += rewardCrystals;
      this.savePlayer(player);
      if (rewardItems.length > 0) {
        this.addInventoryItems(playerId, rewardItems);
      }

      const entry = this.insertLeaderboardEntry(player, result);
      return {
        player,
        achievements: newlyUnlocked.map((achievement) => achievement.id),
        leaderboardEntry: entry,
      };
    });
  }

  // ------------------------------------------------------------ leaderboard

  insertLeaderboardEntry(player: PlayerProfile, result: SessionResult): LeaderboardEntry {
    const entry: LeaderboardEntry = {
      id: newId('lb'),
      gameId: result.gameId,
      difficulty: result.difficulty,
      playerId: player.id,
      playerHandle: player.handle,
      playerAvatar: player.avatar,
      score: result.score,
      detail: describeScore(result),
      achievedAt: new Date().toISOString(),
      rank: 0,
    };
    this.db
      .prepare(
        `INSERT INTO leaderboard
           (id, game_id, difficulty, player_id, player_handle, player_avatar, score, detail, achieved_at)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      )
      .run(
        entry.id,
        entry.gameId,
        entry.difficulty,
        entry.playerId,
        entry.playerHandle,
        entry.playerAvatar,
        entry.score,
        entry.detail,
        entry.achievedAt,
      );
    return entry;
  }

  listLeaderboard(gameId: GameId, difficulty: Difficulty, limit = 50): LeaderboardEntry[] {
    const rows = this.db
      .prepare(
        `SELECT * FROM leaderboard
         WHERE game_id = ? AND difficulty = ?
         ORDER BY score DESC, achieved_at ASC
         LIMIT ?`,
      )
      .all(gameId, difficulty, Math.max(1, Math.min(200, limit))) as Record<string, unknown>[];
    return rows.map((row, index) => ({
      id: String(row.id),
      gameId: String(row.game_id) as GameId,
      difficulty: String(row.difficulty) as Difficulty,
      playerId: String(row.player_id),
      playerHandle: String(row.player_handle),
      playerAvatar: String(row.player_avatar),
      score: Number(row.score),
      detail: String(row.detail ?? ''),
      achievedAt: String(row.achieved_at),
      rank: index + 1,
    }));
  }

  listAllLeaderboardEntries(): LeaderboardEntry[] {
    const rows = this.db
      .prepare('SELECT * FROM leaderboard ORDER BY score DESC')
      .all() as Record<string, unknown>[];
    return rows.map((row, index) => ({
      id: String(row.id),
      gameId: String(row.game_id) as GameId,
      difficulty: String(row.difficulty) as Difficulty,
      playerId: String(row.player_id),
      playerHandle: String(row.player_handle),
      playerAvatar: String(row.player_avatar),
      score: Number(row.score),
      detail: String(row.detail ?? ''),
      achievedAt: String(row.achieved_at),
      rank: index + 1,
    }));
  }

  // ------------------------------------------------------------------ saves

  listSaves(playerId: string, gameId?: GameId): SaveSlot[] {
    const rows = (
      gameId
        ? this.db
            .prepare('SELECT * FROM saves WHERE player_id = ? AND game_id = ? ORDER BY slot')
            .all(playerId, gameId)
        : this.db
            .prepare('SELECT * FROM saves WHERE player_id = ? ORDER BY game_id, slot')
            .all(playerId)
    ) as Record<string, unknown>[];
    return rows.map(mapSave);
  }

  getSave(playerId: string, gameId: GameId, slot: number): SaveSlot | undefined {
    const row = this.db
      .prepare('SELECT * FROM saves WHERE player_id = ? AND game_id = ? AND slot = ?')
      .get(playerId, gameId, slot) as Record<string, unknown> | undefined;
    return row ? mapSave(row) : undefined;
  }

  writeSave(input: {
    playerId: string;
    gameId: GameId;
    slot: number;
    label: string;
    state: Record<string, unknown>;
    summary: SaveSlot['summary'];
    playtimeSeconds: number;
  }): SaveSlot {
    const envelope = parseSaveEnvelope({ state: input.state }, input.gameId);
    const now = new Date().toISOString();
    const existing = this.getSave(input.playerId, input.gameId, input.slot);

    const id = existing?.id ?? newId('sav');
    const createdAt = existing?.createdAt ?? now;

    this.db
      .prepare(
        `INSERT INTO saves
           (id, game_id, player_id, slot, label, version, state, summary, playtime_seconds, created_at, updated_at)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
         ON CONFLICT(player_id, game_id, slot) DO UPDATE SET
           label = excluded.label,
           version = excluded.version,
           state = excluded.state,
           summary = excluded.summary,
           playtime_seconds = excluded.playtime_seconds,
           updated_at = excluded.updated_at`,
      )
      .run(
        id,
        input.gameId,
        input.playerId,
        input.slot,
        input.label,
        envelope.version,
        JSON.stringify(envelope.state),
        JSON.stringify(input.summary),
        input.playtimeSeconds,
        createdAt,
        now,
      );

    return {
      id,
      gameId: input.gameId,
      playerId: input.playerId,
      slot: input.slot,
      label: input.label,
      version: envelope.version,
      state: envelope.state,
      summary: input.summary,
      createdAt,
      updatedAt: now,
      playtimeSeconds: input.playtimeSeconds,
    };
  }

  deleteSave(playerId: string, gameId: GameId, slot: number): boolean {
    const result = this.db
      .prepare('DELETE FROM saves WHERE player_id = ? AND game_id = ? AND slot = ?')
      .run(playerId, gameId, slot);
    return Number(result.changes ?? 0) > 0;
  }

  // ----------------------------------------------------------------- builds

  listBuilds(): BuildRecord[] {
    const rows = this.db
      .prepare('SELECT * FROM builds ORDER BY created_at DESC')
      .all() as Record<string, unknown>[];
    return rows.map(mapBuild);
  }

  createBuild(input: Omit<BuildRecord, 'id' | 'createdAt'>): BuildRecord {
    const build: BuildRecord = {
      ...input,
      id: newId('bld'),
      createdAt: new Date().toISOString(),
    };
    this.db
      .prepare(
        `INSERT INTO builds
           (id, game_id, version, commit_sha, target, status, artifact_path, artifact_size_bytes, notes, created_at)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      )
      .run(
        build.id,
        build.gameId,
        build.version,
        build.commit,
        build.target,
        build.status,
        build.artifactPath,
        build.artifactSizeBytes,
        build.notes,
        build.createdAt,
      );
    return build;
  }

  // ------------------------------------------------------------- publishing

  listPublishStatus(): PublishStatus[] {
    const rows = this.db
      .prepare('SELECT * FROM publish_status ORDER BY game_id, target')
      .all() as Record<string, unknown>[];
    return rows.map(mapPublish);
  }

  setPublishStatus(status: PublishStatus): PublishStatus {
    this.db
      .prepare(
        `INSERT INTO publish_status (game_id, target, state, version, url, notes, updated_at)
         VALUES (?, ?, ?, ?, ?, ?, ?)
         ON CONFLICT(game_id, target) DO UPDATE SET
           state = excluded.state,
           version = excluded.version,
           url = excluded.url,
           notes = excluded.notes,
           updated_at = excluded.updated_at`,
      )
      .run(
        status.gameId,
        status.target,
        status.state,
        status.version,
        status.url,
        status.notes,
        status.updatedAt,
      );
    return status;
  }

  /** Seed default publish rows so the dashboard has something to render. */
  ensurePublishRows(gameIds: readonly GameId[]): void {
    const now = new Date().toISOString();
    for (const gameId of gameIds) {
      for (const target of ['web', 'android', 'sekai'] as const) {
        this.db
          .prepare(
            `INSERT OR IGNORE INTO publish_status (game_id, target, state, version, url, notes, updated_at)
             VALUES (?, ?, 'draft', '', '', '', ?)`,
          )
          .run(gameId, target, now);
      }
    }
  }
}

// ------------------------------------------------------------------- mappers

function mapAccount(row: Record<string, unknown>): Account {
  return {
    id: String(row.id),
    handle: String(row.handle),
    email: String(row.email),
    displayName: String(row.display_name),
    passwordHash: String(row.password_hash),
    createdAt: String(row.created_at),
  };
}

function mapPlayer(row: Record<string, unknown>): PlayerProfile {
  const stats = parseJson<Record<GameId, GameStats>>(
    String(row.stats ?? '{}'),
    emptyStats(String(row.created_at)),
  );
  const level = Number(row.level ?? 1);
  return {
    id: String(row.id),
    handle: String(row.handle),
    displayName: String(row.display_name),
    avatar: String(row.avatar),
    title: String(row.title),
    level,
    xp: Number(row.xp ?? 0),
    xpIntoLevel: Number(row.xp_into_level ?? 0),
    xpToNextLevel: Number(row.xp_to_next_level ?? 120),
    petals: Number(row.petals ?? 0),
    bloomCrystals: Number(row.bloom_crystals ?? 0),
    createdAt: String(row.created_at),
    lastSeenAt: String(row.last_seen_at),
    stats: { ...emptyStats(String(row.created_at)), ...stats },
    unlockedCharacters: parseJson<string[]>(String(row.unlocked_characters ?? '[]'), []),
    unlockedAchievements: parseJson<string[]>(String(row.unlocked_achievements ?? '[]'), []),
    equippedCharacter: String(row.equipped_character ?? 'pip-lily'),
    settings: { ...defaultSettings(), ...parseJson<Partial<PlayerSettings>>(String(row.settings ?? '{}'), {}) },
  };
}

function mapSave(row: Record<string, unknown>): SaveSlot {
  return {
    id: String(row.id),
    gameId: String(row.game_id) as GameId,
    playerId: String(row.player_id),
    slot: Number(row.slot),
    label: String(row.label),
    version: Number(row.version),
    state: parseJson<Record<string, unknown>>(String(row.state ?? '{}'), {}),
    summary: parseJson<SaveSlot['summary']>(String(row.summary ?? '{}'), {}),
    createdAt: String(row.created_at),
    updatedAt: String(row.updated_at),
    playtimeSeconds: Number(row.playtime_seconds ?? 0),
  };
}

function mapBuild(row: Record<string, unknown>): BuildRecord {
  return {
    id: String(row.id),
    gameId: String(row.game_id) as GameId,
    version: String(row.version),
    commit: String(row.commit_sha ?? ''),
    target: String(row.target) as BuildRecord['target'],
    status: String(row.status) as BuildRecord['status'],
    artifactPath: String(row.artifact_path ?? ''),
    artifactSizeBytes: Number(row.artifact_size_bytes ?? 0),
    notes: String(row.notes ?? ''),
    createdAt: String(row.created_at),
  };
}

function mapPublish(row: Record<string, unknown>): PublishStatus {
  return {
    gameId: String(row.game_id) as GameId,
    target: String(row.target) as PublishStatus['target'],
    state: String(row.state) as PublishStatus['state'],
    version: String(row.version ?? ''),
    url: String(row.url ?? ''),
    notes: String(row.notes ?? ''),
    updatedAt: String(row.updated_at),
  };
}

function describeScore(result: SessionResult): string {
  const parts: string[] = [];
  if (result.stats.distance !== undefined) parts.push(`${result.stats.distance}m`);
  if (result.stats.goals !== undefined) parts.push(`${result.stats.goals} goals`);
  if (result.stats.population !== undefined) parts.push(`${result.stats.population} pop`);
  if (result.stats.level !== undefined) parts.push(`level ${result.stats.level}`);
  parts.push(`${result.playtimeSeconds}s`);
  return parts.join(' · ');
}

function emptyItem(itemId: string): InventoryItem {
  return {
    id: itemId,
    name: itemId,
    description: '',
    rarity: 'common',
    quantity: 1,
    usableIn: [],
    icon: '🌸',
    equippable: false,
    equipped: false,
  };
}

export { normalizeSlot };
