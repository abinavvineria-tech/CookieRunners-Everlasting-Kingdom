import { xpForSession, petalsForSession, crystalsForSession, type Difficulty, type SessionResult } from '@everbloom/core';

/** Pure, deterministic engine for Everbloom: The Great Run. Phaser renders this state; tests drive it headlessly. */

export function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export type ObstacleKind = 'bramble' | 'arch';
export interface Obstacle { x: number; kind: ObstacleKind; }
export interface Petal { x: number; y: number; taken: boolean; }

export interface RunState {
  distance: number; score: number; petals: number; speed: number;
  /** Player height above ground (0 = grounded). */
  playerY: number; vy: number; grounded: boolean; sliding: boolean;
  alive: boolean; elapsed: number; obstacles: Obstacle[]; petalsList: Petal[];
  nextSpawnAt: number; rngState: number;
}

export interface RunInput { jump: boolean; slide: boolean; }

const GRAVITY = 1400;
const JUMP_V = 620;
const SPAWN_AHEAD = 900;

export function createRun(seed = 42, speedMultiplier = 1): RunState {
  return {
    distance: 0, score: 0, petals: 0, speed: 260 * speedMultiplier,
    playerY: 0, vy: 0, grounded: true, sliding: false, alive: true, elapsed: 0,
    obstacles: [], petalsList: [], nextSpawnAt: 420, rngState: seed >>> 0,
  };
}

function rng(s: RunState): number {
  // Advance the stored seed so state stays serialisable for save/load.
  let a = s.rngState >>> 0;
  a = (a + 0x6d2b79f5) | 0; s.rngState = a >>> 0;
  let t = Math.imul(a ^ (a >>> 15), 1 | a);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}

/** Advance the world by dt seconds. Player is fixed at x=0; the world scrolls left. */
export function stepRun(s: RunState, input: RunInput, dt: number): RunState {
  if (!s.alive) return s;
  const step = Math.min(dt, 0.05);
  s.elapsed += step;
  s.speed = Math.min(720, s.speed + step * 6);
  const travel = s.speed * step;
  s.distance += travel;

  if (input.jump && s.grounded) { s.vy = JUMP_V; s.grounded = false; s.sliding = false; }
  if (!s.grounded) {
    s.vy -= GRAVITY * step;
    s.playerY += s.vy * step;
    if (s.playerY <= 0) { s.playerY = 0; s.vy = 0; s.grounded = true; }
  }
  s.sliding = input.slide && s.grounded;

  for (const o of s.obstacles) o.x -= travel;
  for (const p of s.petalsList) p.x -= travel;

  // Collisions near player x=0 (width ~28).
  for (const o of s.obstacles) {
    if (Math.abs(o.x) > 26) continue;
    if (o.kind === 'bramble' && s.playerY < 34) s.alive = false; // must jump
    if (o.kind === 'arch' && !s.sliding) s.alive = false; // must slide under
  }
  for (const p of s.petalsList) {
    if (!p.taken && Math.abs(p.x) <= 30 && Math.abs(p.y - (s.playerY + 30)) <= 42) { p.taken = true; s.petals += 1; }
  }
  s.obstacles = s.obstacles.filter((o) => o.x > -120);
  s.petalsList = s.petalsList.filter((p) => p.x > -120 && !p.taken);

  // Spawning ahead of the player.
  while (s.nextSpawnAt < s.distance + SPAWN_AHEAD) {
    const at = s.nextSpawnAt;
    const r = rng(s);
    if (r < 0.62) {
      s.obstacles.push({ x: at - s.distance, kind: rng(s) < 0.65 ? 'bramble' : 'arch' });
    } else {
      const high = rng(s) < 0.4;
      for (let i = 0; i < 3; i++) s.petalsList.push({ x: at - s.distance + i * 56, y: high ? 96 : 34, taken: false });
    }
    s.nextSpawnAt += 280 + rng(s) * 340;
  }
  s.score = Math.floor(s.distance) + s.petals * 50;
  return s;
}

export function runToSession(s: RunState, difficulty: Difficulty = 'normal'): SessionResult {
  const base: SessionResult = {
    gameId: 'great-run', score: s.score, difficulty, playtimeSeconds: Math.round(s.elapsed),
    won: false, xpEarned: 0, petalsEarned: 0, bloomCrystalsEarned: 0, itemsDropped: [],
    stats: { distance: Math.floor(s.distance), petals: s.petals, alive: s.alive },
  };
  base.xpEarned = xpForSession(base);
  base.petalsEarned = petalsForSession(base);
  base.bloomCrystalsEarned = crystalsForSession(base);
  return base;
}
