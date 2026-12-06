import { describe, expect, it } from 'vitest';
import { createPetalCatch, moveBasket, ORIGINAL_CONCEPTS, petalCatchToSession, stepPetalCatch } from '../src/engine.js';

describe('originals petal-catch engine', () => {
  it('registers playable + concept slots honestly', () => {
    expect(ORIGINAL_CONCEPTS.find((c) => c.id === 'petal-catch')?.status).toBe('playable');
    expect(ORIGINAL_CONCEPTS.some((c) => c.status === 'concept')).toBe(true);
  });
  it('catches a petal that lands in the basket', () => {
    const s = createPetalCatch(4, 60);
    s.petals = [{ x: 320, y: s.height - 40, vy: 200, golden: false }];
    stepPetalCatch(s, 1 / 60);
    expect(s.caught).toBeGreaterThanOrEqual(1);
    expect(s.score).toBeGreaterThanOrEqual(50);
  });
  it('missing petals costs lives and basket clamps to the field', () => {
    const s = createPetalCatch(4, 60);
    s.petals = [{ x: 10, y: s.height + 20, vy: 100, golden: false }];
    stepPetalCatch(s, 1 / 60);
    expect(s.lives).toBeLessThan(3);
    moveBasket(s, 99999); expect(s.basketX).toBeLessThanOrEqual(s.width);
    moveBasket(s, -999); expect(s.basketX).toBeGreaterThanOrEqual(0);
  });
  it('finishes at duration and builds a session', () => {
    const s = createPetalCatch(4, 1);
    for (let i = 0; i < 70; i++) stepPetalCatch(s, 1 / 60);
    expect(s.finished).toBe(true);
    const r = petalCatchToSession(s);
    expect(r.gameId).toBe('everbloom-originals');
  });
});
