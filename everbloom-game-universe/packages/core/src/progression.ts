import type {
  Difficulty,
  GameId,
  GameStats,
  PlayerProfile,
  SessionResult,
} from './types.js';
import { GAME_IDS } from './types.js';

/**
 * Shared progression maths.
 *
 * A single XP curve drives every game so that progress earned in the runner
 * is meaningful in the kingdom, the RPG and the football pitch.
 */

/** XP required to advance from `level` to `level + 1`. */
export function xpForLevel(level: number): number {
  const safeLevel = Math.max(1, Math.floor(level));
  // Gentle quadratic ramp: level 2 costs 120, level 10 costs ~1k, level 50 ~14k.
  return Math.round(60 + 28 * safeLevel + 4 * safeLevel ** 1.75);
}

/** Total XP needed to reach `level` from scratch. */
export function cumulativeXpForLevel(level: number): number {
  let total = 0;
  for (let current = 1; current < Math.max(1, Math.floor(level)); current += 1) {
    total += xpForLevel(current);
  }
  return total;
}

/**
 * Resolve a level and remaining XP from a lifetime XP total.
 * Returns the level reached and the XP carried into that level.
 */
export function resolveLevel(totalXp: number): { level: number; xpIntoLevel: number; xpToNextLevel: number } {
  let remaining = Math.max(0, Math.floor(totalXp));
  let level = 1;
  let cost = xpForLevel(level);
  while (remaining >= cost) {
    remaining -= cost;
    level += 1;
    cost = xpForLevel(level);
  }
  return { level, xpIntoLevel: remaining, xpToNextLevel: cost };
}

/** XP multipliers by difficulty — harder runs are worth more. */
const DIFFICULTY_XP: Record<Difficulty, number> = {
  easy: 0.8,
  normal: 1,
  hard: 1.35,
  legendary: 1.85,
};

/** Session length is capped so an idle tab cannot farm XP. */
const MAX_XP_PER_SESSION = 1_500;
const MIN_XP_PER_SESSION = 5;

/**
 * XP earned for a completed session, before any character-stat bonuses.
 */
export function xpForSession(result: SessionResult): number {
  const timeBonus = Math.min(result.playtimeSeconds, 600) * 0.25;
  const scoreBonus = Math.sqrt(Math.max(0, result.score)) * 3;
  const winBonus = result.won ? 40 : 0;
  const raw = (timeBonus + scoreBonus + winBonus) * DIFFICULTY_XP[result.difficulty];
  return Math.max(MIN_XP_PER_SESSION, Math.min(MAX_XP_PER_SESSION, Math.round(raw)));
}

/** Petal (soft currency) reward for a session. */
export function petalsForSession(result: SessionResult): number {
  const base = Math.round(Math.sqrt(Math.max(0, result.score)) * 1.5);
  const winBonus = result.won ? 12 : 0;
  return Math.max(1, (base + winBonus) * DIFFICULTY_XP[result.difficulty]);
}

/** Bloom crystal (premium currency) is rarer — only strong runs earn them. */
export function crystalsForSession(result: SessionResult): number {
  if (result.score < 500) return 0;
  if (result.won && result.difficulty === 'legendary') return 3;
  if (result.won && result.difficulty === 'hard') return 2;
  if (result.score >= 1500) return 1;
  return 0;
}

const DIFFICULTY_ORDER: Difficulty[] = ['easy', 'normal', 'hard', 'legendary'];

export function difficultyRank(difficulty: Difficulty): number {
  return DIFFICULTY_ORDER.indexOf(difficulty);
}

/** Returns the harder of the two difficulties. */
export function maxDifficulty(a: Difficulty, b: Difficulty): Difficulty {
  return difficultyRank(a) >= difficultyRank(b) ? a : b;
}

export function emptyGameStats(now: string): GameStats {
  return {
    plays: 0,
    bestScore: 0,
    totalScore: 0,
    totalPlaytimeSeconds: 0,
    wins: 0,
    losses: 0,
    highestDifficulty: 'easy',
    updatedAt: now,
  };
}

export function emptyStats(now: string): Record<GameId, GameStats> {
  const stats = {} as Record<GameId, GameStats>;
  for (const id of GAME_IDS) {
    stats[id] = emptyGameStats(now);
  }
  return stats;
}

/**
 * Fold a session result into a player's stats and progression totals.
 * Pure: returns new objects and never mutates its input.
 */
export interface ProgressionOutcome {
  player: PlayerProfile;
  xpEarned: number;
  petalsEarned: number;
  bloomCrystalsEarned: number;
  leveledUp: boolean;
  newLevel: number;
}

export function applySession(
  player: PlayerProfile,
  result: SessionResult,
  now: string = new Date().toISOString(),
): ProgressionOutcome {
  const xpEarned = result.xpEarned > 0 ? result.xpEarned : xpForSession(result);
  const petalsEarned = result.petalsEarned > 0 ? result.petalsEarned : petalsForSession(result);
  const bloomCrystalsEarned =
    result.bloomCrystalsEarned > 0 ? result.bloomCrystalsEarned : crystalsForSession(result);

  const totalXp = player.xp + xpEarned;
  const { level, xpIntoLevel, xpToNextLevel } = resolveLevel(totalXp);

  const previous = player.stats[result.gameId] ?? emptyGameStats(now);
  const nextStats: GameStats = {
    plays: previous.plays + 1,
    bestScore: Math.max(previous.bestScore, result.score),
    totalScore: previous.totalScore + result.score,
    totalPlaytimeSeconds: previous.totalPlaytimeSeconds + Math.max(0, result.playtimeSeconds),
    wins: previous.wins + (result.won ? 1 : 0),
    losses: previous.losses + (result.won ? 0 : 1),
    highestDifficulty: maxDifficulty(previous.highestDifficulty, result.difficulty),
    updatedAt: now,
  };

  const stats = { ...player.stats, [result.gameId]: nextStats };

  return {
    player: {
      ...player,
      xp: totalXp,
      level,
      xpIntoLevel,
      xpToNextLevel,
      petals: player.petals + petalsEarned,
      bloomCrystals: player.bloomCrystals + bloomCrystalsEarned,
      stats,
      lastSeenAt: now,
    },
    xpEarned,
    petalsEarned,
    bloomCrystalsEarned,
    leveledUp: level > player.level,
    newLevel: level,
  };
}

/** Progress ratio in the 0..1 range for level bars. */
export function levelProgress(player: PlayerProfile): number {
  if (player.xpToNextLevel <= 0) return 1;
  return Math.min(1, Math.max(0, player.xpIntoLevel / player.xpToNextLevel));
}
