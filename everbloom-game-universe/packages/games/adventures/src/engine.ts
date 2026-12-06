import { xpForSession, petalsForSession, crystalsForSession, type Difficulty, type SessionResult } from '@everbloom/core';

/** Everbloom Adventures — turn-based RPG engine: journey through 3 areas, collect 2 relics, defeat the Dusk Warden. */

export interface Enemy { name: string; hp: number; maxHp: number; attack: number; emoji: string; }
export interface AdventureState {
  areaIndex: number; relics: number; potions: number;
  playerHp: number; playerMaxHp: number; attackPower: number;
  enemy: Enemy | null; kills: number; finished: boolean; won: boolean;
  rngState: number; log: string[]; turn: number;
}
export const AREAS = [
  { name: '🌸 Bloomwood Village', enemy: { name: 'Bramble Imp', hp: 34, attack: 6, emoji: '👺' }, relic: 'Petal Relic' },
  { name: '⭐ Star Ruins', enemy: { name: 'Echo Sentinel', hp: 58, attack: 9, emoji: '🗿' }, relic: 'Star Relic' },
  { name: '🌑 Dusk Spire', enemy: { name: 'The Dusk Warden', hp: 96, attack: 13, emoji: '🦇' }, relic: 'Crown of Dusk' },
] as const;

export function createAdventure(seed = 42): AdventureState {
  return {
    areaIndex: 0, relics: 0, potions: 3, playerHp: 90, playerMaxHp: 90, attackPower: 14,
    enemy: spawnEnemy(0), kills: 0, finished: false, won: false, rngState: seed >>> 0,
    log: ['You enter Bloomwood Village. A Bramble Imp blocks the petal path!'], turn: 0,
  };
}
function spawnEnemy(i: number): Enemy {
  const a = AREAS[i]; return a ? { name: a.enemy.name, hp: a.enemy.hp, maxHp: a.enemy.hp, attack: a.enemy.attack, emoji: a.enemy.emoji } : (null as unknown as Enemy);
}
function rng(s: AdventureState): number {
  let a = s.rngState >>> 0; a = (a + 0x6d2b79f5) | 0; s.rngState = a >>> 0;
  let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}
function enemyTurn(s: AdventureState): void {
  if (!s.enemy || s.enemy.hp <= 0 || s.finished) return;
  const dmg = Math.max(1, Math.round(s.enemy.attack * (0.8 + rng(s) * 0.4)));
  s.playerHp = Math.max(0, s.playerHp - dmg);
  s.log.push(`${s.enemy.emoji} ${s.enemy.name} hits you for ${dmg}.`);
  if (s.playerHp <= 0) { s.finished = true; s.won = false; s.log.push('You fall among the petals… but the kingdom remembers your courage.'); }
}

export type AdventureAction = 'attack' | 'heal' | 'advance';
export function actAdventure(s: AdventureState, action: AdventureAction): AdventureState {
  if (s.finished) return s;
  s.turn++;
  if (action === 'advance') {
    if (s.enemy && s.enemy.hp > 0) { s.log.push('Defeat the guardian before advancing.'); return s; }
    // Already collected relic in this area when enemy died; advance to next.
    if (s.areaIndex >= AREAS.length - 1) return s;
    s.areaIndex++;
    s.enemy = spawnEnemy(s.areaIndex);
    if (s.areaIndex === 1) s.log.push('You reach the Star Ruins. The Echo Sentinel wakes!');
    if (s.areaIndex === 2) s.log.push('The Dusk Spire looms. The Dusk Warden awaits — bring both relics!');
    return s;
  }
  if (!s.enemy || s.enemy.hp <= 0) { s.log.push('No enemy here — Advance to the next area.'); return s; }
  if (action === 'heal') {
    if (s.potions <= 0) { s.log.push('No potions left!'); }
    else { s.potions--; s.playerHp = Math.min(s.playerMaxHp, s.playerHp + 30); s.log.push(`You drink a petal potion (+30 HP, ${s.potions} left).`); }
  } else {
    const dmg = Math.max(1, Math.round(s.attackPower * (0.85 + rng(s) * 0.35)));
    s.enemy.hp = Math.max(0, s.enemy.hp - dmg);
    s.log.push(`You strike ${s.enemy.name} for ${dmg}.`);
    if (s.enemy.hp <= 0) {
      s.kills++;
      const relicName = AREAS[s.areaIndex]?.relic;
      if (s.areaIndex < 2) { s.relics++; s.log.push(`Victory! You claim the ${relicName}! Advance when ready.`); }
      else { s.finished = true; s.won = true; s.relics = 3; s.log.push(`The Dusk Warden falls! You claim the ${relicName}. The Bloomlands are free! 🌸`); }
      return s;
    }
  }
  enemyTurn(s);
  return s;
}

export function adventureScore(s: AdventureState): number {
  return s.kills * 300 + s.relics * 500 + Math.max(0, s.playerHp);
}
export function adventureToSession(s: AdventureState, difficulty: Difficulty = 'normal', playtimeSeconds = 180): SessionResult {
  const base: SessionResult = {
    gameId: 'everbloom-adventures', score: adventureScore(s), difficulty, playtimeSeconds,
    won: s.won, xpEarned: 0, petalsEarned: 0, bloomCrystalsEarned: 0, itemsDropped: [],
    stats: { kills: s.kills, relics: s.relics, area: s.areaIndex + 1, turns: s.turn, hpLeft: s.playerHp },
  };
  base.xpEarned = xpForSession(base); base.petalsEarned = petalsForSession(base); base.bloomCrystalsEarned = crystalsForSession(base);
  return base;
}
