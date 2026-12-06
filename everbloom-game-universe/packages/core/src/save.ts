import type { GameId, SaveSlot } from './types.js';

/**
 * Save/load contracts.
 *
 * Every game stores an opaque state blob, but the envelope around it is
 * shared so the dashboard can list, export and migrate saves uniformly.
 */

/** Current save envelope version. */
export const SAVE_VERSION = 2;

export interface SaveEnvelope<T = Record<string, unknown>> {
  version: number;
  gameId: GameId;
  createdAt: string;
  updatedAt: string;
  state: T;
}

/** A migration step from one version to the next. */
export interface SaveMigration {
  from: number;
  to: number;
  describe: string;
  migrate: (state: Record<string, unknown>) => Record<string, unknown>;
}

/**
 * Version 1 saves stored a flat `progress` number and had no difficulty field.
 * Version 2 introduces structured progress plus a difficulty marker.
 */
export const MIGRATIONS: readonly SaveMigration[] = [
  {
    from: 1,
    to: 2,
    describe: 'Lift flat progress into structured state and add difficulty.',
    migrate: (state) => {
      const flatProgress = typeof state.progress === 'number' ? state.progress : 0;
      const { progress: _dropped, ...rest } = state;
      return {
        ...rest,
        state: {
          ...(typeof state.state === 'object' && state.state ? (state.state as Record<string, unknown>) : {}),
          progress: { score: flatProgress, distance: flatProgress },
          difficulty: state.difficulty ?? 'normal',
        },
      };
    },
  },
];

/** Apply migrations until the payload reaches the current version. */
export function migrateSave(payload: SaveEnvelope): SaveEnvelope {
  let current = { ...payload };
  let guard = 0;

  while (current.version < SAVE_VERSION) {
    if (guard++ > 50) {
      throw new Error('Save migration loop exceeded 50 iterations — refusing to continue.');
    }
    const migration = MIGRATIONS.find((entry) => entry.from === current.version);
    if (!migration) {
      throw new Error(`No migration available from save version ${current.version}.`);
    }
    current = {
      ...current,
      version: migration.to,
      state: migration.migrate(current.state),
    };
  }

  return current;
}

/** Validate and normalise an arbitrary object into a save envelope. */
export function parseSaveEnvelope(input: unknown, gameId: GameId): SaveEnvelope {
  if (!input || typeof input !== 'object') {
    throw new Error('Save payload must be an object.');
  }
  const record = input as Partial<SaveEnvelope>;
  const state =
    typeof record.state === 'object' && record.state !== null
      ? (record.state as Record<string, unknown>)
      : {};
  const now = new Date().toISOString();
  const envelope: SaveEnvelope = {
    version: typeof record.version === 'number' ? record.version : SAVE_VERSION,
    gameId,
    createdAt: typeof record.createdAt === 'string' ? record.createdAt : now,
    updatedAt: typeof record.updatedAt === 'string' ? record.updatedAt : now,
    state,
  };
  return migrateSave(envelope);
}

/** Convert an envelope into the persisted slot shape. */
export function envelopeToSlot(
  envelope: SaveEnvelope,
  playerId: string,
  slot: number,
  label: string,
  summary: SaveSlot['summary'],
  playtimeSeconds: number,
): Omit<SaveSlot, 'id' | 'createdAt' | 'updatedAt'> {
  return {
    gameId: envelope.gameId,
    playerId,
    slot,
    label,
    version: envelope.version,
    state: envelope.state,
    summary,
    playtimeSeconds,
  };
}

/** Slot index for a game, constrained to the game's supported slot count. */
export function normalizeSlot(slot: number, maxSlots: number): number {
  if (!Number.isFinite(slot)) return 0;
  const clamped = Math.floor(slot);
  if (clamped < 0) return 0;
  if (clamped >= maxSlots) return maxSlots - 1;
  return clamped;
}

/** Serialise a save for download. */
export function serializeSave(envelope: SaveEnvelope): string {
  return JSON.stringify(envelope, null, 2);
}

/** Parse a downloaded save file, validating it against the expected game. */
export function deserializeSave(text: string, gameId: GameId): SaveEnvelope {
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    throw new Error('Save file is not valid JSON.');
  }
  return parseSaveEnvelope(parsed, gameId);
}
