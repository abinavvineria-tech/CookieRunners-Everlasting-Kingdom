import type { LeaderboardEntry, LeaderboardQuery } from './types.js';

/**
 * Leaderboard ranking.
 *
 * Scores are ranked descending, ties broken by the earlier achievement time
 * so the ordering is stable and deterministic.
 */

export function compareEntries(a: LeaderboardEntry, b: LeaderboardEntry): number {
  if (b.score !== a.score) return b.score - a.score;
  const timeA = Date.parse(a.achievedAt);
  const timeB = Date.parse(b.achievedAt);
  if (Number.isFinite(timeA) && Number.isFinite(timeB) && timeA !== timeB) {
    return timeA - timeB;
  }
  return a.playerHandle.localeCompare(b.playerHandle);
}

/**
 * Rank a set of entries and assign 1-based positions.
 * Returns a new array; the input is not mutated.
 */
export function rankEntries(entries: readonly LeaderboardEntry[]): LeaderboardEntry[] {
  return [...entries].sort(compareEntries).map((entry, index) => ({
    ...entry,
    rank: index + 1,
  }));
}

/** Filter a leaderboard to a specific game and difficulty. */
export function selectEntries(
  entries: readonly LeaderboardEntry[],
  query: LeaderboardQuery,
): LeaderboardEntry[] {
  const filtered = entries.filter(
    (entry) => entry.gameId === query.gameId && entry.difficulty === query.difficulty,
  );
  return rankEntries(filtered).slice(0, Math.max(1, query.limit));
}

/** The rank a given score would take, without inserting it. */
export function rankForScore(
  entries: readonly LeaderboardEntry[],
  gameId: LeaderboardQuery['gameId'],
  difficulty: LeaderboardQuery['difficulty'],
  score: number,
): number {
  const pool = entries.filter(
    (entry) => entry.gameId === gameId && entry.difficulty === difficulty,
  );
  return pool.filter((entry) => entry.score > score).length + 1;
}

/** The single best entry for a player in a game, if any. */
export function bestEntryFor(
  entries: readonly LeaderboardEntry[],
  playerId: string,
  gameId: LeaderboardQuery['gameId'],
  difficulty: LeaderboardQuery['difficulty'],
): LeaderboardEntry | undefined {
  return entries
    .filter(
      (entry) =>
        entry.playerId === playerId &&
        entry.gameId === gameId &&
        entry.difficulty === difficulty,
    )
    .sort(compareEntries)[0];
}

/** Human-readable medal for the top three positions. */
export function rankBadge(rank: number): string {
  if (rank === 1) return '🥇';
  if (rank === 2) return '🥈';
  if (rank === 3) return '🥉';
  return '🌸';
}
