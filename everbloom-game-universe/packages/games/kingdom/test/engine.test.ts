import { describe, expect, it } from 'vitest';
import { applyAction, createKingdom, kingdomScore, kingdomToSession } from '../src/engine.js';

describe('kingdom engine', () => {
  it('builds with treasury and boosts happiness', () => {
    const s = createKingdom(3);
    applyAction(s, 'garden');
    expect(s.buildings.garden).toBe(2);
    expect(s.treasury).toBeLessThan(120);
    expect(s.happiness).toBeGreaterThan(55);
  });
  it('refuses unaffordable actions without going negative on that cost path', () => {
    const s = createKingdom(3); s.treasury = 0;
    applyAction(s, 'hall');
    expect(s.buildings.hall).toBe(0);
  });
  it('seasons tick income and eventually finish a 12-season reign', () => {
    const s = createKingdom(3);
    for (let i = 0; i < 12; i++) applyAction(s, 'rest');
    expect(s.finished).toBe(true);
    expect(kingdomScore(s)).toBeGreaterThan(0);
    const r = kingdomToSession(s);
    expect(r.gameId).toBe('everbloom-kingdom');
    expect(r.xpEarned).toBeGreaterThan(0);
  });
  it('hunger hurts happiness when food runs out', () => {
    const s = createKingdom(3); s.food = 0; s.population = 400; const before = s.happiness;
    applyAction(s, 'rest');
    expect(s.happiness).toBeLessThan(before);
  });
});
