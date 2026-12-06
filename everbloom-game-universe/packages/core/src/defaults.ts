import type {
  Difficulty,
  GameId,
  InventoryItem,
  PlayerProfile,
  PlayerSettings,
} from './types.js';
import { GAME_IDS } from './types.js';
import { emptyStats, resolveLevel } from './progression.js';

/**
 * Factory helpers that build well-formed domain objects.
 * Used by the server on registration and by tests as fixtures.
 */

export const DEFAULT_SETTINGS: PlayerSettings = {
  masterVolume: 0.8,
  musicVolume: 0.6,
  sfxVolume: 0.8,
  reducedMotion: false,
  highContrast: false,
  colorBlindMode: 'off',
  screenShake: true,
  showFps: false,
  locale: 'en',
  theme: 'royal',
};

export function defaultSettings(): PlayerSettings {
  return { ...DEFAULT_SETTINGS };
}

/** Default inventory: a small starting stack of petal tokens. */
export function defaultInventory(): InventoryItem[] {
  return [
    {
      id: 'petal-token',
      name: 'Petal Token',
      description: 'A pressed bloom token. Accepted by every Everbloom merchant.',
      rarity: 'common',
      quantity: 10,
      usableIn: [...GAME_IDS],
      icon: '🌸',
      equippable: false,
      equipped: false,
    },
  ];
}

export interface CreatePlayerOptions {
  id: string;
  handle: string;
  displayName?: string;
  now?: string;
  inventory?: InventoryItem[];
}

/** Build a fresh player profile with level 1 and starter contents. */
export function createPlayer(options: CreatePlayerOptions): PlayerProfile {
  const now = options.now ?? new Date().toISOString();
  const levelState = resolveLevel(0);
  return {
    id: options.id,
    handle: options.handle,
    displayName: options.displayName ?? options.handle,
    avatar: '/art/avatars/default.svg',
    title: 'Novice Bloom',
    level: levelState.level,
    xp: 0,
    xpIntoLevel: levelState.xpIntoLevel,
    xpToNextLevel: levelState.xpToNextLevel,
    petals: 0,
    bloomCrystals: 0,
    createdAt: now,
    lastSeenAt: now,
    stats: emptyStats(now),
    unlockedCharacters: ['pip-lily', 'bramble-king'],
    unlockedAchievements: [],
    equippedCharacter: 'pip-lily',
    settings: defaultSettings(),
  };
}

/** Fresh stats map for a brand new player. */
export function freshStats(now = new Date().toISOString()): Record<GameId, ReturnType<typeof emptyStats>[GameId]> {
  return emptyStats(now);
}

export const DIFFICULTIES: readonly Difficulty[] = ['easy', 'normal', 'hard', 'legendary'];

export function isDifficulty(value: unknown): value is Difficulty {
  return typeof value === 'string' && (DIFFICULTIES as readonly string[]).includes(value);
}

export function isGameId(value: unknown): value is GameId {
  return typeof value === 'string' && (GAME_IDS as readonly string[]).includes(value);
}

/** Titles awarded at each level milestone. */
const TITLES: readonly { level: number; title: string }[] = [
  { level: 1, title: 'Novice Bloom' },
  { level: 5, title: 'Petal Squire' },
  { level: 10, title: 'Court Bloom' },
  { level: 20, title: 'Royal Gardener' },
  { level: 30, title: 'Bloom Chancellor' },
  { level: 40, title: 'Everbloom Sovereign' },
  { level: 50, title: 'One Everlasting Bloom' },
];

export function titleForLevel(level: number): string {
  let title = TITLES[0]?.title ?? 'Novice Bloom';
  for (const entry of TITLES) {
    if (level >= entry.level) title = entry.title;
  }
  return title;
}
