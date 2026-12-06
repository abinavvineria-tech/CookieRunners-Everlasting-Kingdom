import { DatabaseSync } from 'node:sqlite';
import { mkdirSync } from 'node:fs';
import { dirname } from 'node:path';
import { randomUUID } from 'node:crypto';

/**
 * SQLite persistence layer.
 *
 * Uses Node's built-in `node:sqlite` module so the server has zero native
 * dependencies. The database file lives outside the repository by default
 * (see `resolveDatabasePath`) and is never committed.
 */

export interface DatabaseOptions {
  /** File path for the SQLite database. `:memory:` is supported for tests. */
  path: string;
  /** Enables WAL mode. Disabled automatically for in-memory databases. */
  wal?: boolean;
}

export type Db = DatabaseSync;

const SCHEMA = `
CREATE TABLE IF NOT EXISTS accounts (
  id            TEXT PRIMARY KEY,
  handle        TEXT NOT NULL UNIQUE,
  email         TEXT NOT NULL UNIQUE,
  display_name  TEXT NOT NULL,
  password_hash TEXT NOT NULL,
  created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
  token      TEXT PRIMARY KEY,
  account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_account ON sessions(account_id);

CREATE TABLE IF NOT EXISTS players (
  id         TEXT PRIMARY KEY,
  account_id TEXT NOT NULL UNIQUE REFERENCES accounts(id) ON DELETE CASCADE,
  handle     TEXT NOT NULL UNIQUE,
  display_name TEXT NOT NULL,
  avatar     TEXT NOT NULL,
  title      TEXT NOT NULL,
  level      INTEGER NOT NULL DEFAULT 1,
  xp         INTEGER NOT NULL DEFAULT 0,
  xp_into_level INTEGER NOT NULL DEFAULT 0,
  xp_to_next_level INTEGER NOT NULL DEFAULT 120,
  petals     INTEGER NOT NULL DEFAULT 0,
  bloom_crystals INTEGER NOT NULL DEFAULT 0,
  equipped_character TEXT NOT NULL DEFAULT 'pip-lily',
  unlocked_characters TEXT NOT NULL DEFAULT '[]',
  unlocked_achievements TEXT NOT NULL DEFAULT '[]',
  settings   TEXT NOT NULL DEFAULT '{}',
  stats      TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  last_seen_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS inventory (
  player_id TEXT NOT NULL REFERENCES players(id) ON DELETE CASCADE,
  item_id   TEXT NOT NULL,
  quantity  INTEGER NOT NULL DEFAULT 0,
  equipped  INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (player_id, item_id)
);

CREATE TABLE IF NOT EXISTS leaderboard (
  id           TEXT PRIMARY KEY,
  game_id      TEXT NOT NULL,
  difficulty   TEXT NOT NULL,
  player_id    TEXT NOT NULL,
  player_handle TEXT NOT NULL,
  player_avatar TEXT NOT NULL,
  score        INTEGER NOT NULL,
  detail       TEXT NOT NULL DEFAULT '',
  achieved_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_leaderboard_lookup
  ON leaderboard(game_id, difficulty, score DESC);

CREATE TABLE IF NOT EXISTS saves (
  id         TEXT PRIMARY KEY,
  game_id    TEXT NOT NULL,
  player_id  TEXT NOT NULL REFERENCES players(id) ON DELETE CASCADE,
  slot       INTEGER NOT NULL,
  label      TEXT NOT NULL,
  version    INTEGER NOT NULL,
  state      TEXT NOT NULL,
  summary    TEXT NOT NULL DEFAULT '{}',
  playtime_seconds INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE (player_id, game_id, slot)
);
CREATE INDEX IF NOT EXISTS idx_saves_player ON saves(player_id, game_id);

CREATE TABLE IF NOT EXISTS builds (
  id           TEXT PRIMARY KEY,
  game_id      TEXT NOT NULL,
  version      TEXT NOT NULL,
  commit_sha   TEXT NOT NULL DEFAULT '',
  target       TEXT NOT NULL,
  status       TEXT NOT NULL,
  artifact_path TEXT NOT NULL DEFAULT '',
  artifact_size_bytes INTEGER NOT NULL DEFAULT 0,
  notes        TEXT NOT NULL DEFAULT '',
  created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS publish_status (
  game_id    TEXT NOT NULL,
  target     TEXT NOT NULL,
  state      TEXT NOT NULL,
  version    TEXT NOT NULL DEFAULT '',
  url        TEXT NOT NULL DEFAULT '',
  notes      TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL,
  PRIMARY KEY (game_id, target)
);
`;

/**
 * Resolve the database location.
 * Defaults to a location outside the repository so the file is never committed.
 */
export function resolveDatabasePath(explicit?: string): string {
  if (explicit) return explicit;
  const home = process.env.HOME ?? process.env.USERPROFILE ?? '.';
  return `${home}/.everbloom/game-universe.db`;
}

export function openDatabase(options: DatabaseOptions): Db {
  const { path, wal = true } = options;
  const isMemory = path === ':memory:' || path.startsWith('file::memory:');

  if (!isMemory) {
    mkdirSync(dirname(path), { recursive: true });
  }

  const db = new DatabaseSync(path);
  db.exec('PRAGMA foreign_keys = ON;');
  if (!isMemory && wal) {
    db.exec('PRAGMA journal_mode = WAL;');
  }
  db.exec(SCHEMA);
  return db;
}

export function newId(prefix = ''): string {
  const id = randomUUID();
  return prefix ? `${prefix}_${id}` : id;
}

/**
 * Run a function inside a transaction.
 *
 * Nested calls use SQLite SAVEPOINTs so helper methods can safely open their
 * own transaction while an outer one is active.
 */
export function transaction<T>(db: Db, fn: () => T): T {
  const depth = transactionDepth.get(db) ?? 0;
  const savepoint = `sp_${depth}`;

  if (depth === 0) {
    db.exec('BEGIN');
  } else {
    db.exec(`SAVEPOINT ${savepoint}`);
  }
  transactionDepth.set(db, depth + 1);

  try {
    const result = fn();
    transactionDepth.set(db, depth);
    if (depth === 0) {
      db.exec('COMMIT');
    } else {
      db.exec(`RELEASE ${savepoint}`);
    }
    return result;
  } catch (error) {
    transactionDepth.set(db, depth);
    if (depth === 0) {
      db.exec('ROLLBACK');
    } else {
      db.exec(`ROLLBACK TO ${savepoint}`);
      db.exec(`RELEASE ${savepoint}`);
    }
    throw error;
  }
}

/** Per-connection transaction nesting depth. */
const transactionDepth = new WeakMap<Db, number>();
