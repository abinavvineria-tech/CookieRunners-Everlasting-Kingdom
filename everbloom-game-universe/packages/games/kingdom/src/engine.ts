import { xpForSession, petalsForSession, crystalsForSession, type Difficulty, type SessionResult } from '@everbloom/core';

/** Everbloom Kingdom — pure simulation engine. One "year" = 4 seasons; play 3 years (12 seasons). */

export type KingdomAction = 'garden' | 'market' | 'hall' | 'library' | 'festival' | 'trade' | 'rest';
export interface Buildings { garden: number; market: number; hall: number; library: number; }
export interface KingdomState {
  season: number; treasury: number; food: number; happiness: number; population: number;
  buildings: Buildings; finished: boolean; rngState: number; log: string[];
}
export const ACTION_COSTS: Record<KingdomAction, { treasury: number; food: number; label: string }> = {
  garden: { treasury: 30, food: 0, label: '🌸 Build Garden (+happiness)' },
  market: { treasury: 45, food: 0, label: '🛖 Build Market (+income)' },
  hall: { treasury: 60, food: 0, label: '🏰 Build Hall (+population)' },
  library: { treasury: 50, food: 0, label: '📚 Build Library (+score)' },
  festival: { treasury: 15, food: 10, label: '🎉 Hold Festival (+happiness)' },
  trade: { treasury: 0, food: 15, label: '🧺 Trade Food (+treasury)' },
  rest: { treasury: 0, food: 0, label: '🍃 Rest a Season (end turn)' },
};
export const MAX_SEASONS = 12;

export function createKingdom(seed = 42): KingdomState {
  return { season: 1, treasury: 120, food: 60, happiness: 55, population: 40, buildings: { garden: 1, market: 0, hall: 0, library: 0 }, finished: false, rngState: seed >>> 0, log: ['A new reign begins in the Bloomfields.'] };
}
function rng(s: KingdomState): number {
  let a = s.rngState >>> 0; a = (a + 0x6d2b79f5) | 0; s.rngState = a >>> 0;
  let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}
const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));

/** Apply one immediate action ('rest' also ends the season). */
export function applyAction(s: KingdomState, action: KingdomAction): KingdomState {
  if (s.finished) return s;
  const cost = ACTION_COSTS[action];
  if (s.treasury < cost.treasury || s.food < cost.food) { s.log.push(`Not enough resources for ${cost.label}.`); return s; }
  s.treasury -= cost.treasury; s.food -= cost.food;
  switch (action) {
    case 'garden': s.buildings.garden++; s.happiness = clamp(s.happiness + 7, 0, 100); break;
    case 'market': s.buildings.market++; break;
    case 'hall': s.buildings.hall++; s.population += 15; break;
    case 'library': s.buildings.library++; break;
    case 'festival': s.happiness = clamp(s.happiness + 12, 0, 100); break;
    case 'trade': s.treasury += 40; break;
    case 'rest': break;
  }
  s.log.push(cost.label.replace(/^[^\s]+\s/, ''));
  if (action === 'rest') tickSeason(s);
  return s;
}

/** End-of-season economy: taxes, food, growth, and one seeded event. */
export function tickSeason(s: KingdomState): KingdomState {
  const income = 18 + s.buildings.market * 14 + s.buildings.library * 3;
  s.treasury += income;
  s.food += 22 + s.buildings.garden * 6;
  const foodNeed = Math.ceil(s.population / 5);
  s.food -= foodNeed;
  if (s.food < 0) { s.food = 0; s.happiness = clamp(s.happiness - 15, 0, 100); s.log.push('The granaries are empty — the people go hungry.'); }
  // Happiness drifts toward a level set by gardens/halls/festivals.
  const target = clamp(45 + s.buildings.garden * 6 + s.buildings.hall * 4, 5, 95);
  s.happiness = clamp(s.happiness + Math.sign(target - s.happiness) * Math.min(4, Math.abs(target - s.happiness)), 0, 100);
  if (s.happiness >= 70 && rng(s) < 0.5) s.population += 6;
  // Seeded seasonal event
  const r = rng(s);
  if (r < 0.15) { s.treasury += 35; s.log.push('A travelling caravan pays richly for bloom silk (+35 treasury).'); }
  else if (r < 0.3) { s.happiness = clamp(s.happiness + 6, 0, 100); s.log.push('Pure Vanilla\'s blessing settles over the kingdom (+happiness).'); }
  else if (r < 0.42) { s.food = Math.max(0, s.food - 12); s.log.push('Storm winds flatten some crops (−12 food).'); }
  if (s.season >= MAX_SEASONS) { s.finished = true; s.log.push('Three years of reign complete. The chroniclers take up their pens.'); }
  else s.season++;
  return s;
}

export function kingdomScore(s: KingdomState): number {
  return Math.max(0, Math.round(s.treasury + s.food + s.population * 4 + s.happiness * 10 + (s.buildings.garden + s.buildings.market + s.buildings.hall + s.buildings.library) * 120));
}
export function kingdomToSession(s: KingdomState, difficulty: Difficulty = 'normal', playtimeSeconds = 120): SessionResult {
  const base: SessionResult = {
    gameId: 'everbloom-kingdom', score: kingdomScore(s), difficulty, playtimeSeconds,
    won: s.finished && s.happiness >= 60, xpEarned: 0, petalsEarned: 0, bloomCrystalsEarned: 0, itemsDropped: [],
    stats: { seasons: Math.min(s.season, MAX_SEASONS), happiness: Math.round(s.happiness), population: s.population, treasury: Math.round(s.treasury), gardens: s.buildings.garden, markets: s.buildings.market, halls: s.buildings.hall, libraries: s.buildings.library },
  };
  base.xpEarned = xpForSession(base); base.petalsEarned = petalsForSession(base); base.bloomCrystalsEarned = crystalsForSession(base);
  return base;
}
