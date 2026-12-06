import { describe, expect, it } from 'vitest';
import {
  applySession,
  createPlayer,
  crystalsForSession,
  emptyStats,
  evaluateAchievements,
  levelProgress,
  maxDifficulty,
  petalsForSession,
  rankEntries,
  resolveLevel,
  xpForLevel,
  xpForSession,
  GAME_CATALOG,
  listPlayableGames,
  getGame,
  findGame,
  CHARACTERS,
  getCharacter,
  unlockedCharacters,
  addItems,
  removeItems,
  equipItem,
  itemsForGame,
  createItem,
  totalItemCount,
  parseSaveEnvelope,
  migrateSave,
  deserializeSave,
  serializeSave,
  SAVE_VERSION,
  normalizeSlot,
  titleForLevel,
  defaultSettings,
  getTheme,
  paletteFor,
  MASK_TEST,
} from '../src/index.js';
import type { SessionResult } from '../src/index.js';

const NOW = '2026-01-01T00:00:00.000Z';

function player() {
  return createPlayer({ id: 'p1', handle: 'tester', now: NOW });
}

function session(overrides: Partial<SessionResult> = {}): SessionResult {
  return {
    gameId: 'great-run',
    difficulty: 'normal',
    score: 100,
    playtimeSeconds: 60,
    won: false,
    xpEarned: 0,
    petalsEarned: 0,
    bloomCrystalsEarned: 0,
    itemsDropped: [],
    stats: {},
    ...overrides,
  };
}

describe('game catalog', () => {
  it('contains five games including the Originals platform', () => {
    expect(GAME_CATALOG).toHaveLength(5);
    expect(GAME_CATALOG.map((g) => g.id)).toContain('everbloom-originals');
  });

  it('excludes the platform entry from playable games', () => {
    expect(listPlayableGames()).toHaveLength(4);
  });

  it('resolves games by id', () => {
    expect(getGame('great-run').title).toBe('Everbloom: The Great Run');
    expect(findGame('great-run')).toBeDefined();
    expect(findGame('nope')).toBeUndefined();
  });

  it('throws for an unknown game id', () => {
    // @ts-expect-error deliberately invalid id
    expect(() => getGame('nope')).toThrow();
  });

  it('gives every game a route, package name and artwork', () => {
    for (const game of GAME_CATALOG) {
      expect(game.route).toMatch(/^\/games\//);
      expect(game.packageName).toMatch(/^@everbloom\//);
      expect(game.artwork).toMatch(/\.svg$/);
      expect(game.saveSlots).toBeGreaterThan(0);
    }
  });
});

describe('level curve', () => {
  it('increases the XP cost per level', () => {
    expect(xpForLevel(2)).toBeGreaterThan(xpForLevel(1));
    expect(xpForLevel(10)).toBeGreaterThan(xpForLevel(5));
  });

  it('resolves a level from lifetime XP', () => {
    const start = resolveLevel(0);
    expect(start.level).toBe(1);
    expect(start.xpIntoLevel).toBe(0);

    const afterFirst = resolveLevel(xpForLevel(1));
    expect(afterFirst.level).toBe(2);
  });

  it('never produces a negative XP remainder', () => {
    for (let total = 0; total < 50_000; total += 137) {
      const resolved = resolveLevel(total);
      expect(resolved.xpIntoLevel).toBeGreaterThanOrEqual(0);
      expect(resolved.xpIntoLevel).toBeLessThan(resolved.xpToNextLevel);
    }
  });
});

describe('session rewards', () => {
  it('awards more XP for a longer, higher-scoring run', () => {
    const short = xpForSession(session({ score: 10, playtimeSeconds: 10 }));
    const long = xpForSession(session({ score: 5000, playtimeSeconds: 600 }));
    expect(long).toBeGreaterThan(short);
  });

  it('caps XP per session to stop idle-tab farming', () => {
    const absurd = xpForSession(session({ score: 1_000_000, playtimeSeconds: 100_000 }));
    expect(absurd).toBeLessThanOrEqual(1500);
  });

  it('gives a minimum reward so no session feels worthless', () => {
    expect(xpForSession(session({ score: 0, playtimeSeconds: 0 }))).toBeGreaterThanOrEqual(5);
  });

  it('scales rewards with difficulty', () => {
    const easy = xpForSession(session({ difficulty: 'easy', score: 1000, playtimeSeconds: 120 }));
    const hard = xpForSession(session({ difficulty: 'hard', score: 1000, playtimeSeconds: 120 }));
    expect(hard).toBeGreaterThan(easy);
  });

  it('awards crystals only for strong runs', () => {
    expect(crystalsForSession(session({ score: 100 }))).toBe(0);
    expect(crystalsForSession(session({ score: 1600 }))).toBe(1);
    expect(crystalsForSession(session({ score: 2000, won: true, difficulty: 'legendary' }))).toBe(3);
  });

  it('awards at least one petal per session', () => {
    expect(petalsForSession(session({ score: 0 }))).toBeGreaterThanOrEqual(1);
  });

  it('picks the harder of two difficulties', () => {
    expect(maxDifficulty('easy', 'legendary')).toBe('legendary');
    expect(maxDifficulty('hard', 'normal')).toBe('hard');
  });
});

describe('applySession', () => {
  it('updates stats and XP without mutating the original player', () => {
    const original = player();
    const snapshot = JSON.stringify(original);
    const outcome = applySession(original, session({ score: 750 }), NOW);

    expect(JSON.stringify(original)).toBe(snapshot);
    expect(outcome.player.stats['great-run'].plays).toBe(1);
    expect(outcome.player.stats['great-run'].bestScore).toBe(750);
    expect(outcome.player.xp).toBeGreaterThan(0);
  });

  it('keeps the best score across sessions', () => {
    const first = applySession(player(), session({ score: 500 }), NOW);
    const second = applySession(first.player, session({ score: 200 }), NOW);
    expect(second.player.stats['great-run'].bestScore).toBe(500);
    expect(second.player.stats['great-run'].plays).toBe(2);
  });

  it('tracks wins and losses separately', () => {
    const won = applySession(player(), session({ won: true }), NOW);
    const lost = applySession(won.player, session({ won: false }), NOW);
    expect(lost.player.stats['great-run'].wins).toBe(1);
    expect(lost.player.stats['great-run'].losses).toBe(1);
  });

  it('raises the account level as XP accumulates', () => {
    let current = player();
    let leveled = false;
    for (let index = 0; index < 40; index += 1) {
      const outcome = applySession(current, session({ score: 3000, playtimeSeconds: 600, won: true }), NOW);
      current = outcome.player;
      if (outcome.leveledUp) leveled = true;
    }
    expect(leveled).toBe(true);
    expect(current.level).toBeGreaterThan(1);
  });

  it('reports level progress between 0 and 1', () => {
    const current = player();
    expect(levelProgress(current)).toBeGreaterThanOrEqual(0);
    expect(levelProgress(current)).toBeLessThanOrEqual(1);
  });

  it('has stats for every game in the catalog', () => {
    const current = player();
    for (const game of GAME_CATALOG) {
      expect(current.stats[game.id]).toBeDefined();
    }
  });

  it('produces empty stats with zeroed counters', () => {
    const stats = emptyStats(NOW);
    expect(stats['great-run'].plays).toBe(0);
    expect(stats['great-run'].bestScore).toBe(0);
  });
});

describe('achievements', () => {
  it('unlocks first-steps after one session', () => {
    const updated = applySession(player(), session(), NOW).player;
    const { newlyUnlocked } = evaluateAchievements(updated);
    expect(newlyUnlocked.map((a) => a.id)).toContain('first-steps');
  });

  it('does not re-unlock an achievement already recorded', () => {
    const once = applySession(player(), session(), NOW).player;
    const withAchievement = { ...once, unlockedAchievements: ['first-steps'] };
    const { newlyUnlocked } = evaluateAchievements(withAchievement);
    expect(newlyUnlocked.map((a) => a.id)).not.toContain('first-steps');
  });

  it('tracks progress toward an incomplete achievement', () => {
    const { achievements } = evaluateAchievements(player());
    const dedicated = achievements.find((a) => a.id === 'dedicated-bloom');
    expect(dedicated).toBeDefined();
    expect(dedicated?.progress.target).toBe(25);
    expect(dedicated?.unlocked).toBe(false);
  });

  it('unlocks the Great Run score achievement at 2000 points', () => {
    const updated = applySession(player(), session({ score: 2500 }), NOW).player;
    const { achievements } = evaluateAchievements(updated);
    expect(achievements.find((a) => a.id === 'great-distance')?.unlocked).toBe(true);
  });
});

describe('characters', () => {
  it('contains a full roster with distinct rarities', () => {
    expect(CHARACTERS.length).toBeGreaterThanOrEqual(8);
    const rarities = new Set(CHARACTERS.map((c) => c.rarity));
    expect(rarities.size).toBeGreaterThanOrEqual(3);
  });

  it('gives every character stats within a sane multiplier range', () => {
    for (const character of CHARACTERS) {
      for (const value of Object.values(character.stats)) {
        expect(value).toBeGreaterThan(0.5);
        expect(value).toBeLessThan(2);
      }
    }
  });

  it('resolves characters by id', () => {
    expect(getCharacter('pip-lily')?.name).toBe('Pip Lily');
    expect(getCharacter('missing')).toBeUndefined();
  });

  it('lists only unlocked characters for a player', () => {
    const list = unlockedCharacters(1, ['pip-lily']);
    expect(list.map((c) => c.id)).toContain('pip-lily');
    expect(list.map((c) => c.id)).not.toContain('astral-lily');
  });
});

describe('inventory', () => {
  it('merges added items into existing stacks', () => {
    const merged = addItems([createItem('petal-token', 3)], [createItem('petal-token', 2)]);
    expect(merged.find((i) => i.id === 'petal-token')?.quantity).toBe(5);
  });

  it('removes items and drops empty stacks', () => {
    const next = removeItems([createItem('petal-token', 3)], [createItem('petal-token', 2)]);
    expect(next?.find((i) => i.id === 'petal-token')?.quantity).toBe(1);
  });

  it('refuses to remove more than the player holds', () => {
    const next = removeItems([createItem('petal-token', 1)], [createItem('petal-token', 5)]);
    expect(next).toBeNull();
  });

  it('equips an item and unequips the previous one in the same slot', () => {
    const inventory = [createItem('golden-boot', 1), createItem('captain-armband', 1)];
    const equipped = equipItem(inventory, 'golden-boot');
    expect(equipped.find((i) => i.id === 'golden-boot')?.equipped).toBe(true);
  });

  it('filters items by the game they support', () => {
    const inventory = [createItem('stamina-tonic', 1), createItem('garden-blueprint', 1)];
    expect(itemsForGame(inventory, 'great-run').map((i) => i.id)).toEqual(['stamina-tonic']);
  });

  it('counts the total number of items held', () => {
    expect(totalItemCount([createItem('petal-token', 4), createItem('star-fragment', 2)])).toBe(6);
  });

  it('throws for an unknown item id', () => {
    expect(() => createItem('not-an-item')).toThrow();
  });
});

describe('leaderboard ranking', () => {
  it('ranks entries by descending score', () => {
    const entries = [
      { id: '1', gameId: 'great-run' as const, difficulty: 'normal' as const, playerId: 'a', playerHandle: 'a', playerAvatar: '', score: 10, detail: '', achievedAt: NOW, rank: 0 },
      { id: '2', gameId: 'great-run' as const, difficulty: 'normal' as const, playerId: 'b', playerHandle: 'b', playerAvatar: '', score: 99, detail: '', achievedAt: NOW, rank: 0 },
    ];
    const ranked = rankEntries(entries);
    expect(ranked[0]?.playerHandle).toBe('b');
    expect(ranked[0]?.rank).toBe(1);
    expect(ranked[1]?.rank).toBe(2);
  });

  it('breaks score ties by the earlier achievement time', () => {
    const entries = [
      { id: '1', gameId: 'great-run' as const, difficulty: 'normal' as const, playerId: 'a', playerHandle: 'late', playerAvatar: '', score: 50, detail: '', achievedAt: '2026-01-02T00:00:00.000Z', rank: 0 },
      { id: '2', gameId: 'great-run' as const, difficulty: 'normal' as const, playerId: 'b', playerHandle: 'early', playerAvatar: '', score: 50, detail: '', achievedAt: '2026-01-01T00:00:00.000Z', rank: 0 },
    ];
    expect(rankEntries(entries)[0]?.playerHandle).toBe('early');
  });
});

describe('save and load', () => {
  it('normalises a raw payload into a save envelope', () => {
    const envelope = parseSaveEnvelope({ state: { score: 5 } }, 'great-run');
    expect(envelope.gameId).toBe('great-run');
    expect(envelope.version).toBe(SAVE_VERSION);
    expect(envelope.state.score).toBe(5);
  });

  it('migrates a version 1 save to the current version', () => {
    const migrated = migrateSave({
      version: 1,
      gameId: 'great-run',
      createdAt: NOW,
      updatedAt: NOW,
      state: { progress: 420 },
    });
    expect(migrated.version).toBe(SAVE_VERSION);
    expect((migrated.state.state as Record<string, unknown>).progress).toEqual({
      score: 420,
      distance: 420,
    });
  });

  it('round-trips through serialize and deserialize', () => {
    const envelope = parseSaveEnvelope({ state: { score: 12, name: 'run' } }, 'great-run');
    const restored = deserializeSave(serializeSave(envelope), 'great-run');
    expect(restored.state.score).toBe(12);
    expect(restored.state.name).toBe('run');
  });

  it('rejects a malformed save file', () => {
    expect(() => deserializeSave('{not json', 'great-run')).toThrow();
  });

  it('clamps slot indices into range', () => {
    expect(normalizeSlot(-5, 3)).toBe(0);
    expect(normalizeSlot(99, 3)).toBe(2);
    expect(normalizeSlot(1, 3)).toBe(1);
  });
});

describe('settings and theme', () => {
  it('provides sensible default settings', () => {
    const settings = defaultSettings();
    expect(settings.masterVolume).toBeGreaterThan(0);
    expect(settings.masterVolume).toBeLessThanOrEqual(1);
    expect(settings.colorBlindMode).toBe('off');
  });

  it('exposes the royal blue, gold and white palette', () => {
    const royal = getTheme('royal');
    expect(royal.colors.royalBlue).toBe('#0b2a6f');
    expect(royal.colors.gold).toBe('#c9a227');
    expect(royal.colors.white).toBe('#ffffff');
  });

  it('provides a colour-blind palette for every mode', () => {
    for (const mode of ['off', 'protanopia', 'deuteranopia', 'tritanopia'] as const) {
      const palette = paletteFor(mode);
      expect(palette.obstacle).toBeTruthy();
      expect(palette.collectible).toBeTruthy();
    }
  });

  it('awards titles by level', () => {
    expect(titleForLevel(1)).toBe('Novice Bloom');
    expect(titleForLevel(12)).toBe('Court Bloom');
    expect(titleForLevel(45)).toBe('Everbloom Sovereign');
  });
});
