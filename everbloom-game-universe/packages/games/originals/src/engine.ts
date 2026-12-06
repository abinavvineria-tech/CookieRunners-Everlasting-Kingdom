import { xpForSession, petalsForSession, crystalsForSession, type Difficulty, type SessionResult } from '@everbloom/core';

/**
 * Everbloom Originals — an expandable concept platform.
 * First concept: Petal Catch. New concepts register here with their own engine;
 * the dashboard renders them from ORIGINAL_CONCEPTS without code changes elsewhere.
 */
export interface OriginalConcept { id: string; title: string; tagline: string; status: 'playable' | 'concept'; }
export const ORIGINAL_CONCEPTS: readonly OriginalConcept[] = [
  { id: 'petal-catch', title: 'Petal Catch', tagline: 'Catch falling petals in Pip Lily\'s basket. Miss three and the breeze wins.', status: 'playable' },
  { id: 'bloom-memory', title: 'Bloom Memory', tagline: 'A flower-memory matching board. (Concept — engine slot reserved.)', status: 'concept' },
  { id: 'star-chart', title: 'Star Chart', tagline: 'Trace constellations over the Bloomfields. (Concept — engine slot reserved.)', status: 'concept' },
];

export interface FallingPetal { x: number; y: number; vy: number; golden: boolean; }
export interface PetalCatchState {
  width: number; height: number; basketX: number; basketWidth: number;
  petals: FallingPetal[]; score: number; caught: number; missed: number; lives: number;
  elapsed: number; duration: number; finished: boolean; rngState: number; spawnTimer: number;
}
export function createPetalCatch(seed = 42, duration = 45): PetalCatchState {
  return { width: 640, height: 360, basketX: 320, basketWidth: 84, petals: [], score: 0, caught: 0, missed: 0, lives: 3, elapsed: 0, duration, finished: false, rngState: seed >>> 0, spawnTimer: 0 };
}
function rng(s: PetalCatchState): number {
  let a = s.rngState >>> 0; a = (a + 0x6d2b79f5) | 0; s.rngState = a >>> 0;
  let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}
export function moveBasket(s: PetalCatchState, x: number): void {
  s.basketX = Math.max(s.basketWidth / 2, Math.min(s.width - s.basketWidth / 2, x));
}
/** Advance one tick. Basket catch zone is the bottom 28px band. */
export function stepPetalCatch(s: PetalCatchState, dt: number): PetalCatchState {
  if (s.finished) return s;
  const step = Math.min(dt, 0.05);
  s.elapsed += step;
  if (s.elapsed >= s.duration) { s.finished = true; return s; }
  s.spawnTimer -= step;
  if (s.spawnTimer <= 0) {
    s.spawnTimer = Math.max(0.35, 0.9 - s.elapsed * 0.008);
    s.petals.push({ x: 20 + rng(s) * (s.width - 40), y: -16, vy: 130 + rng(s) * 120 + s.elapsed * 2, golden: rng(s) < 0.12 });
  }
  const catchY = s.height - 28;
  const remaining: FallingPetal[] = [];
  for (const p of s.petals) {
    p.y += p.vy * step;
    if (p.y >= catchY - 14 && p.y <= catchY + 16 && Math.abs(p.x - s.basketX) <= s.basketWidth / 2 + 8) {
      s.caught++; s.score += p.golden ? 150 : 50;
    } else if (p.y > s.height + 10) {
      s.missed++; s.lives--;
      if (s.lives <= 0) { s.finished = true; break; }
    } else remaining.push(p);
  }
  s.petals = remaining;
  return s;
}
export function petalCatchToSession(s: PetalCatchState, difficulty: Difficulty = 'normal'): SessionResult {
  const base: SessionResult = {
    gameId: 'everbloom-originals', score: s.score, difficulty, playtimeSeconds: Math.round(s.elapsed),
    won: s.finished && s.elapsed >= s.duration && s.lives > 0, xpEarned: 0, petalsEarned: 0, bloomCrystalsEarned: 0, itemsDropped: [],
    stats: { caught: s.caught, missed: s.missed, concept: 'petal-catch' },
  };
  base.xpEarned = xpForSession(base); base.petalsEarned = petalsForSession(base); base.bloomCrystalsEarned = crystalsForSession(base);
  return base;
}
