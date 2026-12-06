import { xpForSession, petalsForSession, crystalsForSession, type Difficulty, type SessionResult } from '@everbloom/core';

/** Cookie Runners United — tournament engine (fictional CRU continuity, kept separate from official canon). */

export type Tactic = 'attacking' | 'balanced' | 'defensive';
export const TACTIC_MODS: Record<Tactic, { attack: number; defence: number; label: string }> = {
  attacking: { attack: 1.3, defence: 0.82, label: '⚔️ Attacking' },
  balanced: { attack: 1.0, defence: 1.0, label: '⚖️ Balanced' },
  defensive: { attack: 0.8, defence: 1.3, label: '🛡️ Defensive' },
};
export interface Opponent { name: string; rating: number; emoji: string; }
export const OPPONENTS: readonly Opponent[] = [
  { name: 'GingerBrave Rovers', rating: 68, emoji: '🟠' },
  { name: 'Moonlight FC', rating: 74, emoji: '🌙' },
  { name: 'Burning Spice United', rating: 79, emoji: '🌶️' },
  { name: 'Dark Enchantress XI', rating: 84, emoji: '🔮' },
  { name: 'Shadow Milk All-Stars', rating: 88, emoji: '🍼' },
];
export interface MatchResult { stage: string; opponent: string; goalsFor: number; goalsAgainst: number; events: string[]; }
export interface TournamentState {
  squadRating: number; stageIndex: number; played: MatchResult[]; points: number;
  finished: boolean; champion: boolean; rngState: number; tactic: Tactic;
}
export const STAGES = ['Group Match 1', 'Group Match 2', 'Group Match 3', 'Semi-Final', '🏆 Final'] as const;

export function createTournament(seed = 42, squadRating = 76): TournamentState {
  return { squadRating, stageIndex: 0, played: [], points: 0, finished: false, champion: false, rngState: seed >>> 0, tactic: 'balanced' };
}
function rng(s: TournamentState): number {
  let a = s.rngState >>> 0; a = (a + 0x6d2b79f5) | 0; s.rngState = a >>> 0;
  let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}

export function playNextMatch(s: TournamentState, tactic: Tactic): MatchResult {
  const opp = OPPONENTS[Math.min(s.stageIndex, OPPONENTS.length - 1)] ?? OPPONENTS[0]!;
  const stage = STAGES[Math.min(s.stageIndex, STAGES.length - 1)] ?? 'Match';
  const mods = TACTIC_MODS[tactic]; s.tactic = tactic;
  const attackEdge = (s.squadRating - opp.rating) / 10 + (mods.attack - 1) * 1.2;
  const defendEdge = (s.squadRating - opp.rating) / 10 + (mods.defence - 1) * 1.2;
  let goalsFor = 0; let goalsAgainst = 0; const events: string[] = [];
  for (let minute = 1; minute <= 90; minute++) {
    if (rng(s) < 0.018 + Math.max(0, attackEdge) * 0.004) { goalsFor++; events.push(`${minute}' ⚽ CRU score! (${goalsFor}–${goalsAgainst})`); }
    if (rng(s) < 0.016 + Math.max(0, -defendEdge) * 0.004) { goalsAgainst++; events.push(`${minute}' 😖 ${opp.name} score (${goalsFor}–${goalsAgainst})`); }
  }
  if (goalsFor > goalsAgainst) s.points += 3; else if (goalsFor === goalsAgainst) s.points += 1;
  const result: MatchResult = { stage, opponent: opp.name, goalsFor, goalsAgainst, events: events.length ? events : ['A goalless chess match.'] };
  s.played.push(result);
  s.stageIndex++;
  // Knockout elimination: lose semi/final = out. Group stage always completes.
  const isKnockout = s.stageIndex > 3;
  if (isKnockout && goalsFor <= goalsAgainst) { s.finished = true; s.champion = false; }
  else if (s.stageIndex >= STAGES.length) { s.finished = true; s.champion = goalsFor > goalsAgainst; }
  return result;
}

export function cruScore(s: TournamentState): number {
  const goalBonus = s.played.reduce((sum, m) => sum + m.goalsFor * 200, 0);
  return s.points * 100 + goalBonus + (s.champion ? 2000 : 0) + s.played.length * 50;
}
export function cruToSession(s: TournamentState, difficulty: Difficulty = 'normal', playtimeSeconds = 150): SessionResult {
  const base: SessionResult = {
    gameId: 'cru-football', score: cruScore(s), difficulty, playtimeSeconds,
    won: s.champion, xpEarned: 0, petalsEarned: 0, bloomCrystalsEarned: 0, itemsDropped: [],
    stats: { matches: s.played.length, points: s.points, goals: s.played.reduce((n, m) => n + m.goalsFor, 0), tactic: s.tactic, champion: s.champion },
  };
  base.xpEarned = xpForSession(base); base.petalsEarned = petalsForSession(base); base.bloomCrystalsEarned = crystalsForSession(base);
  return base;
}
