import { describe, expect, it } from 'vitest';
import { createRun, stepRun, runToSession } from '../src/engine.js';

describe('great-run engine', () => {
  it('scores distance over time', () => {
    const s = createRun(7);
    for (let i = 0; i < 120; i++) stepRun(s, { jump: false, slide: false }, 1 / 60);
    expect(s.distance).toBeGreaterThan(300);
    expect(s.score).toBeGreaterThan(0);
  });
  it('jumping clears a low bramble', () => {
    const s = createRun(7);
    s.playerY = 60; s.grounded = false; s.vy = 0;
    s.obstacles = [{ x: 0, kind: 'bramble' }];
    stepRun(s, { jump: false, slide: false }, 1 / 60);
    expect(s.alive).toBe(true);
  });
  it('running into a bramble ends the run', () => {
    const s = createRun(7);
    s.obstacles = [{ x: 0, kind: 'bramble' }];
    stepRun(s, { jump: false, slide: false }, 1 / 60);
    expect(s.alive).toBe(false);
  });
  it('sliding under an arch survives, standing does not', () => {
    const a = createRun(7); a.obstacles = [{ x: 0, kind: 'arch' }];
    stepRun(a, { jump: false, slide: true }, 1 / 60);
    expect(a.alive).toBe(true);
    const b = createRun(7); b.obstacles = [{ x: 0, kind: 'arch' }];
    stepRun(b, { jump: false, slide: false }, 1 / 60);
    expect(b.alive).toBe(false);
  });
  it('collects petals and builds a session result', () => {
    const s = createRun(7);
    s.petalsList = [{ x: 0, y: 30, taken: false }];
    stepRun(s, { jump: false, slide: false }, 1 / 60);
    expect(s.petals).toBe(1);
    const r = runToSession(s);
    expect(r.gameId).toBe('great-run');
    expect(r.xpEarned).toBeGreaterThan(0);
  });
  it('is deterministic for a given seed', () => {
    const run = () => { const s = createRun(99); for (let i = 0; i < 60; i++) stepRun(s, { jump: i % 30 === 0, slide: false }, 1 / 60); return s.score; };
    expect(run()).toBe(run());
  });
});
