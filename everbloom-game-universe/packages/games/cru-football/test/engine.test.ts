import { describe, expect, it } from 'vitest';
import { createTournament, cruScore, cruToSession, playNextMatch } from '../src/engine.js';

describe('cru-football engine', () => {
  it('plays a full group + knockout run', () => {
    const s = createTournament(21, 80);
    let guard = 0;
    while (!s.finished && guard++ < 10) playNextMatch(s, 'balanced');
    expect(s.played.length).toBeGreaterThanOrEqual(3);
    expect(s.played[0]?.stage).toContain('Group');
    expect(cruScore(s)).toBeGreaterThan(0);
  });
  it('knockout loss ends the tournament early', () => {
    const s = createTournament(21, 40); // weak squad vs 88-rated finalists
    let guard = 0;
    while (!s.finished && guard++ < 10) playNextMatch(s, 'attacking');
    expect(s.finished).toBe(true);
    expect(s.champion).toBe(false);
  });
  it('is deterministic for a seed + tactic', () => {
    const run = () => { const s = createTournament(9, 76); playNextMatch(s, 'defensive'); return s.played[0]; };
    expect(run()).toEqual(run());
  });
  it('builds a session result', () => {
    const s = createTournament(9);
    playNextMatch(s, 'balanced');
    const r = cruToSession(s);
    expect(r.gameId).toBe('cru-football');
    expect(r.xpEarned).toBeGreaterThan(0);
  });
});
